import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import sys
import tempfile
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch
import subprocess
import unittest

from ip_scanner_helper.domain.operations import power_request, share_path
from ip_scanner_helper.infrastructure.windows_admin import NativeWindowsAdministration, WorkstationUser, SharedResource, Session
from ip_scanner_helper.infrastructure.windows_admin_client import WindowsAdministrationClient


class NativeAdministrationTests(unittest.TestCase):
    def setUp(self):
        self.buffers = []
        self.library = SimpleNamespace(NetApiBufferFree=Mock(return_value=0))
        self.loader = Mock(return_value=self.library)
        self.admin = NativeWindowsAdministration(self.loader)

    def enum(self, structure, values, status=0):
        def call(server, level, buffer, limit, read, total, resume):
            self.assertEqual(server, "\\\\192.0.2.2")
            self.assertEqual(level, 1)
            data = (structure * len(values))(*values)
            self.buffers.append(data)
            C.cast(buffer, C.POINTER(C.c_void_p))[0] = C.cast(data, C.c_void_p)
            C.cast(read, C.POINTER(W.DWORD))[0] = len(values)
            C.cast(total, C.POINTER(W.DWORD))[0] = len(values)
            return status
        return Mock(side_effect=call)

    def test_fallback_accounts_are_not_claimed_to_be_interactive_users(self):
        self.library.NetWkstaUserEnum = self.enum(WorkstationUser, [WorkstationUser("carlos", "EMPRESA", "", "")])
        with patch.object(self.admin, "_sessions", side_effect=OSError("WTS negado")):
            result = self.admin.execute({"action": "users", "ip": "192.0.2.2"})
        self.assertEqual(result["users"][0]["username"], "carlos")
        self.assertIn("não confirma", result["note"])
        self.assertEqual(result["source"], "NetWkstaUserEnum")
        self.library.NetApiBufferFree.assert_called_once()

    def test_wts_active_and_disconnected_sessions_keep_state_and_release_all_buffers(self):
        data = (Session * 2)(Session(1, "console", 0), Session(2, "RDP-Tcp#0", 4))
        self.buffers.append(data)
        def enumerate_sessions(handle, reserved, version, buffer, count):
            self.assertEqual((handle, reserved, version), (123, 0, 1))
            C.cast(buffer, C.POINTER(C.POINTER(Session)))[0] = C.cast(data, C.POINTER(Session))
            C.cast(count, C.POINTER(W.DWORD))[0] = 2
            return 1
        def query(handle, session, field, buffer, size):
            text = C.create_unicode_buffer(f"user{session}" if field == 5 else "EMPRESA")
            self.buffers.append(text)
            C.cast(buffer, C.POINTER(C.c_void_p))[0] = C.cast(text, C.c_void_p)
            C.cast(size, C.POINTER(W.DWORD))[0] = C.sizeof(text)
            return 1
        self.library.WTSOpenServerW = Mock(return_value=123)
        self.library.WTSEnumerateSessionsW = Mock(side_effect=enumerate_sessions)
        self.library.WTSQuerySessionInformationW = Mock(side_effect=query)
        self.library.WTSFreeMemory, self.library.WTSCloseServer = Mock(), Mock()
        result = self.admin.execute({"action": "users", "ip": "192.0.2.2"})
        self.assertEqual([(r["username"], r["state"]) for r in result["users"]], [("user1", "Ativa"), ("user2", "Desconectada")])
        self.assertEqual(result["source"], "WTS")
        self.assertFalse(result["partial"])
        self.assertEqual(self.library.WTSFreeMemory.call_count, 5)
        self.library.WTSCloseServer.assert_called_once_with(123)

    def test_share_enumeration_preserves_special_flags_and_releases_native_buffer(self):
        self.library.NetShareEnum = self.enum(SharedResource, [SharedResource("C$", 0x80000000, "Admin"), SharedResource("Publico", 0, "Documentos")])
        result = self.admin.execute({"action": "shares", "ip": "192.0.2.2"})
        self.assertEqual(result["shares"][0]["type"], 0x80000000)
        self.assertIn("não verifica", result["note"])
        self.library.NetApiBufferFree.assert_called_once()

    def test_access_denied_still_frees_returned_buffer(self):
        self.library.NetShareEnum = self.enum(SharedResource, [SharedResource("Publico", 0, "")], 5)
        with self.assertRaisesRegex(OSError, "Acesso negado"):
            self.admin.execute({"action": "shares", "ip": "192.0.2.2"})
        self.library.NetApiBufferFree.assert_called_once()

    def test_nonadvancing_pagination_returns_partial_instead_of_looping(self):
        self.library.NetShareEnum = self.enum(SharedResource, [SharedResource("Publico", 0, "")], 234)
        result = self.admin.execute({"action": "shares", "ip": "192.0.2.2"})
        self.assertTrue(result["partial"])
        self.assertEqual(self.library.NetShareEnum.call_count, 2)
        self.assertEqual(self.library.NetApiBufferFree.call_count, 2)

    def test_shutdown_uses_explicit_remote_target_and_never_forces_applications(self):
        self.library.InitiateSystemShutdownExW = Mock(return_value=1)
        request = power_request("192.0.2.2", "reboot", 60, "Manutenção")
        result = self.admin.execute(request)
        args = self.library.InitiateSystemShutdownExW.call_args.args
        self.assertEqual(args[:5], ("\\\\192.0.2.2", "Manutenção", 60, False, True))
        self.assertNotEqual(args[5], 0)
        self.assertTrue(result["accepted"])
        self.assertIn("não confirmada", result["note"])

    def test_invalid_requests_never_load_a_dll(self):
        for request in ({"ip": "127.0.0.1", "action": "shutdown"}, {"ip": "", "action": "reboot"},
                        {"action": "shares"}, {"ip": "192.0.2.2", "action": "reboot", "delay": 0, "message": "TI"}):
            with self.subTest(request=request), self.assertRaises(ValueError):
                self.admin.execute(request)
        self.loader.assert_not_called()

    def test_power_access_denied_is_not_accepted_or_retried(self):
        self.library.InitiateSystemShutdownExW = Mock(return_value=0)
        C.set_last_error(5)
        with self.assertRaisesRegex(OSError, "Acesso negado"):
            self.admin.execute(power_request("192.0.2.2", "shutdown", 60, "TI"))
        self.library.InitiateSystemShutdownExW.assert_called_once()

    def test_unc_names_cannot_escape_the_enumerated_host(self):
        self.assertEqual(share_path("192.0.2.2", "Arquivos"), "\\\\192.0.2.2\\Arquivos")
        for name in ("..", "\\evil\\share", "a/b", "a:b", "<x>", "a\n"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                share_path("192.0.2.2", name)


class WindowsHelperTests(unittest.TestCase):
    def test_helper_cli_rejects_unknown_action_without_personal_files_or_network_call(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, "-I", "-B", "-m", "ip_scanner_helper", "--windows-helper"],
                                    input=b'{"action":"invalid","ip":"192.0.2.2"}', capture_output=True, timeout=10,
                                    env=dict(os.environ, LOCALAPPDATA=directory), cwd=directory,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("inválida", json.loads(result.stdout)["error"])
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_cancelled_or_invalid_requests_never_launch_helper(self):
        event = Event()
        event.set()
        with patch("ip_scanner_helper.infrastructure.windows_admin_client.subprocess.Popen") as launch:
            with self.assertRaises(OSError):
                WindowsAdministrationClient().request({"action": "users", "ip": "192.0.2.2"}, event)
            with self.assertRaises(ValueError):
                WindowsAdministrationClient().request({"action": "shutdown", "ip": "127.0.0.1"}, Event())
        launch.assert_not_called()

    def test_process_response_and_access_denied_are_returned_without_shell(self):
        process = Mock(returncode=0)
        process.poll.return_value = 0
        process.communicate.return_value = (json.dumps({"error": "Acesso negado"}).encode(), b"")
        with patch("ip_scanner_helper.infrastructure.windows_admin_client.subprocess.Popen", return_value=process) as launch:
            with self.assertRaisesRegex(OSError, "Acesso negado"):
                WindowsAdministrationClient().request({"action": "users", "ip": "192.0.2.2"}, Event())
        self.assertNotIn("shell", launch.call_args.kwargs)
        self.assertIn("--windows-helper", launch.call_args.args[0])

    def test_cancellation_kills_rpc_helper_and_power_result_is_explicitly_uncertain(self):
        event = Event()
        process = Mock(returncode=None)
        process.poll.return_value = None
        def slow(*args, **kwargs):
            event.set()
            if process.kill.called:
                return b"", b""
            raise subprocess.TimeoutExpired("helper", .1)
        process.communicate.side_effect = slow
        with patch("ip_scanner_helper.infrastructure.windows_admin_client.subprocess.Popen", return_value=process):
            with self.assertRaisesRegex(OSError, "pode ter sido recebido"):
                WindowsAdministrationClient().request(power_request("192.0.2.2", "shutdown", 60, "TI"), event)
        process.kill.assert_called_once()
