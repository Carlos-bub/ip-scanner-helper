"""Killable Win32 helper: RPC calls cannot consume inventory worker threads."""

import json
import subprocess
import sys
import time

from ip_scanner_helper.domain.operations import power_request, remote_address


class WindowsAdministrationClient:
    def request(self, request, cancelled):
        request = dict(request)
        request["ip"] = remote_address(request.get("ip"))
        action = request.get("action")
        if action not in ("users", "shares", "shutdown", "reboot", "abort"):
            raise ValueError("Operação Windows inválida.")
        if action in ("shutdown", "reboot"):
            request = power_request(request["ip"], action, request.get("delay"), request.get("message"))
        if cancelled.is_set():
            raise OSError("Operação cancelada antes do envio.")
        command = [sys.executable, "--windows-helper"] if getattr(sys, "frozen", False) else [sys.executable, "-I", "-B", "-m", "ip_scanner_helper", "--windows-helper"]
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        payload = json.dumps(request).encode("utf-8")
        deadline = time.monotonic() + (10 if action in ("shutdown", "reboot", "abort") else 5)
        try:
            while True:
                if cancelled.is_set() or time.monotonic() >= deadline:
                    uncertain = " O pedido de energia pode ter sido recebido; não repita automaticamente." if action in ("shutdown", "reboot", "abort") else ""
                    raise OSError(("Operação cancelada." if cancelled.is_set() else "Prazo de consulta Windows atingido.") + uncertain)
                try:
                    output, _ = process.communicate(payload, timeout=.1)
                    break
                except subprocess.TimeoutExpired:
                    payload = None
            if process.returncode or len(output) > 512 * 1024:
                raise OSError("O auxiliar Windows falhou ou excedeu o limite de resposta.")
            result = json.loads(output.decode("utf-8"))
            if not isinstance(result, dict):
                raise ValueError("Resposta do auxiliar Windows inválida.")
            if result.get("error"):
                raise OSError(str(result["error"]))
            return result
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=2)
