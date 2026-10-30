"""Win32 administration, executed only inside an explicitly invoked helper."""

import ctypes as C
from ctypes import wintypes as W
import json
import os
import sys

from ip_scanner_helper.domain.operations import remote_address, power_request


class WorkstationUser(C.Structure):
    _fields_ = [(name, W.LPWSTR) for name in ("username", "domain", "other_domains", "logon_server")]


class SharedResource(C.Structure):
    _fields_ = [("name", W.LPWSTR), ("type", W.DWORD), ("remark", W.LPWSTR)]


class Session(C.Structure):
    _fields_ = [("id", W.DWORD), ("station", W.LPWSTR), ("state", C.c_int)]


def win_error(code):
    if code == 5:
        return "Acesso negado pela máquina remota (código 5)."
    return f"Consulta Windows indisponível (código {code}). Confira permissões, serviços e firewall."


class NativeWindowsAdministration:
    def __init__(self, loader=None):
        if loader is None:
            if os.name != "nt":
                raise OSError("Este recurso requer Windows.")
            loader = lambda name: C.WinDLL(name, use_last_error=True)
        self.loader = loader

    def _enum(self, ip, function, structure):
        library = self.loader("netapi32")
        enum = getattr(library, function)
        enum.argtypes = [W.LPWSTR, W.DWORD, C.POINTER(C.c_void_p), W.DWORD,
                         C.POINTER(W.DWORD), C.POINTER(W.DWORD), C.POINTER(W.DWORD)]
        enum.restype = W.DWORD
        library.NetApiBufferFree.argtypes = [C.c_void_p]
        library.NetApiBufferFree.restype = W.DWORD
        rows, resume, previous = [], W.DWORD(0), -1
        for _ in range(32):
            buffer, read, total = C.c_void_p(), W.DWORD(), W.DWORD()
            status = 0
            try:
                status = enum(f"\\\\{ip}", 1, C.byref(buffer), 65536, C.byref(read), C.byref(total), C.byref(resume))
                if status not in (0, 234):
                    raise OSError(win_error(status))
                if read.value > 1024 or (read.value and not buffer.value):
                    raise OSError("Resposta Windows inválida ou acima do limite.")
                values = C.cast(buffer, C.POINTER(structure))
                for i in range(read.value):
                    item = values[i]
                    rows.append({name: (getattr(item, name) or "")[:256] if kind == W.LPWSTR else int(getattr(item, name))
                                 for name, kind in structure._fields_})
                    if len(rows) >= 1024:
                        return rows, True
            finally:
                if buffer.value:
                    library.NetApiBufferFree(buffer)
            if status == 0:
                return rows, False
            if resume.value == previous or read.value == 0:
                return rows, True
            previous = resume.value
        return rows, True

    def _sessions(self, ip):
        library = self.loader("wtsapi32")
        library.WTSOpenServerW.argtypes = [W.LPWSTR]
        library.WTSOpenServerW.restype = W.HANDLE
        library.WTSCloseServer.argtypes = [W.HANDLE]
        library.WTSCloseServer.restype = None
        library.WTSFreeMemory.argtypes = [C.c_void_p]
        library.WTSFreeMemory.restype = None
        library.WTSEnumerateSessionsW.argtypes = [W.HANDLE, W.DWORD, W.DWORD, C.POINTER(C.POINTER(Session)), C.POINTER(W.DWORD)]
        library.WTSEnumerateSessionsW.restype = W.BOOL
        library.WTSQuerySessionInformationW.argtypes = [W.HANDLE, W.DWORD, C.c_int, C.POINTER(C.c_void_p), C.POINTER(W.DWORD)]
        library.WTSQuerySessionInformationW.restype = W.BOOL
        handle = library.WTSOpenServerW(ip)
        if not handle:
            raise OSError(win_error(C.get_last_error()))
        buffer, count = C.POINTER(Session)(), W.DWORD()
        try:
            if not library.WTSEnumerateSessionsW(handle, 0, 1, C.byref(buffer), C.byref(count)):
                raise OSError(win_error(C.get_last_error()))
            if count.value > 1024 or (count.value and not buffer):
                raise OSError("Resposta de sessões acima do limite ou inválida.")
            rows, partial = [], False
            for i in range(count.value):
                session = buffer[i]
                if session.state not in (0, 4):
                    continue
                values = []
                for field in (5, 7):  # WTSUserName, WTSDomainName
                    text, size = C.c_void_p(), W.DWORD()
                    try:
                        if not library.WTSQuerySessionInformationW(handle, session.id, field, C.byref(text), C.byref(size)):
                            partial = True
                            values.append("")
                        elif text.value and 2 <= size.value <= 65536:
                            values.append(C.wstring_at(text, size.value // 2).rstrip("\0")[:256])
                        else:
                            partial = True
                            values.append("")
                    finally:
                        if text.value:
                            library.WTSFreeMemory(text)
                if values[0]:
                    rows.append({"username": values[0], "domain": values[1], "session_id": session.id,
                                 "state": "Ativa" if session.state == 0 else "Desconectada"})
            return {"users": rows, "partial": partial, "source": "WTS", "note": "Sessões reportadas pelo Windows; pode haver várias pessoas e sessões desconectadas."}
        finally:
            if buffer:
                library.WTSFreeMemory(buffer)
            library.WTSCloseServer(handle)

    def execute(self, request):
        ip = remote_address(request.get("ip"))
        action = request.get("action")
        if action == "users":
            try:
                return self._sessions(ip)
            except OSError as error:
                fallback_reason = str(error)
            rows, partial = self._enum(ip, "NetWkstaUserEnum", WorkstationUser)
            return {"users": [dict(row, state="Tipo de sessão não distinguido") for row in rows],
                    "partial": partial, "source": "NetWkstaUserEnum",
                    "note": "Contas observadas; inclui logons de serviço/lote e não confirma usuário interativo. WTS indisponível: " + fallback_reason}
        if action == "shares":
            rows, partial = self._enum(ip, "NetShareEnum", SharedResource)
            return {"shares": rows, "partial": partial, "source": "NetShareEnum nível 1",
                    "note": "Enumeração com a identidade Windows atual; não verifica leitura, escrita ou acesso anônimo."}
        if action in ("shutdown", "reboot"):
            validated = power_request(ip, action, request.get("delay"), request.get("message"))
            library = self.loader("advapi32")
            function = library.InitiateSystemShutdownExW
            function.argtypes = [W.LPWSTR, W.LPWSTR, W.DWORD, W.BOOL, W.BOOL, W.DWORD]
            function.restype = W.BOOL
            # Planned maintenance; never force unsaved applications closed.
            if not function(f"\\\\{ip}", validated["message"], validated["delay"], False, action == "reboot", 0x80040001):
                raise OSError(win_error(C.get_last_error()))
            return {"accepted": True, "note": "Solicitação aceita pelo Windows; conclusão não confirmada. Aplicativos não serão forçados a fechar."}
        if action == "abort":
            function = self.loader("advapi32").AbortSystemShutdownW
            function.argtypes, function.restype = [W.LPWSTR], W.BOOL
            if not function(f"\\\\{ip}"):
                raise OSError(win_error(C.get_last_error()))
            return {"accepted": True, "note": "Pedido de cancelamento aceito pelo Windows."}
        raise ValueError("Operação Windows inválida.")


def worker_main():
    """Bounded JSON protocol; never select localhost for malformed requests."""
    def pipe_stream(number, mode):
        # PyInstaller's windowed bootloader sets sys.stdin/stdout to None even
        # when the parent supplied pipe handles. Recover only those handles.
        import msvcrt
        kernel = C.WinDLL("kernel32", use_last_error=True)
        kernel.GetStdHandle.argtypes, kernel.GetStdHandle.restype = [W.DWORD], W.HANDLE
        handle = kernel.GetStdHandle(number)
        if not handle or handle == C.c_void_p(-1).value:
            raise OSError("Canal do auxiliar Windows indisponível.")
        descriptor = msvcrt.open_osfhandle(handle, os.O_BINARY | (os.O_RDONLY if mode == "rb" else os.O_WRONLY))
        return os.fdopen(descriptor, mode)

    source = getattr(sys.stdin, "buffer", None) or pipe_stream(-10, "rb")
    destination = getattr(sys.stdout, "buffer", None) or pipe_stream(-11, "wb")
    try:
        data = source.read(4097)
        if len(data) > 4096:
            raise ValueError("Solicitação acima do limite.")
        request = json.loads(data)
        if not isinstance(request, dict):
            raise ValueError("Solicitação inválida.")
        result = NativeWindowsAdministration().execute(request)
    except (ValueError, OSError, TypeError) as exc:
        result = {"error": str(exc)}
    except Exception:
        result = {"error": "Falha no auxiliar Windows; resposta indisponível."}
    destination.write(json.dumps(result, ensure_ascii=True).encode("utf-8"))
    destination.flush()
    return 0
