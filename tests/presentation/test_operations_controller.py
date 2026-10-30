from queue import Queue
from types import SimpleNamespace
from unittest.mock import Mock
from unittest.mock import patch
import unittest

from PySide6.QtCore import QCoreApplication

from ip_scanner_helper.bootstrap import create_desktop_services
from ip_scanner_helper.domain.network_context import NetworkContext
from ip_scanner_helper.presentation.qt_controller import ScannerController


class OperationsControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.service = SimpleNamespace(events=Queue(), running=False, cancel=Mock(), start=Mock(return_value="test"))
        self.c = ScannerController(self.service, create_desktop_services(), auto_discover=False)
        self.addCleanup(self.c.close)
        self.c.setEnvironmentName("Matriz")

    def test_favorite_scan_passes_only_explicit_addresses_to_existing_service(self):
        self.c.operations._received_favorites([{"ip": "192.0.2.2", "nome": "SW"}, {"ip": "192.0.2.90", "nome": "PC"}], None)
        self.c.operations.scanFavorites("public", 2, 10)
        targets, options = self.service.start.call_args.args
        self.assertEqual(targets, ["192.0.2.2", "192.0.2.90"])
        snapshot = options.network_context.snapshot("test", targets)
        self.assertEqual(snapshot["target_count"], 2)
        self.assertEqual(snapshot["environment_id"], NetworkContext.named_environment_id("Matriz"))
        self.assertEqual(self.c.table.rowCount(), 2)
        self.assertEqual(self.c.devices, [])
        self.assertNotIn("offline", self.c.table.records[0]["status"].lower())

    def test_unobserved_favorite_can_be_selected_and_removed_without_claiming_presence(self):
        self.c.operations._received_favorites([{"ip": "192.0.2.2", "nome": "SW"}], None)
        self.c.operations.showFavorites(True)
        self.c.selectRow(0)
        self.assertEqual(self.c.state["selected"]["ip"], "192.0.2.2")
        self.assertEqual(self.c.state["selected"]["status"], "Sem observação nesta coleta")
        self.assertEqual(self.c.devices, [])

    def test_favorite_view_does_not_reuse_observations_from_another_network(self):
        self.c.devices = [{"ip": "192.0.2.2", "nome": "Servidor de outra rede", "tipo": "Servidor"}]
        self.c._inventory_context = NetworkContext.for_scan("", environment_label="Filial", environment_confirmed=True).snapshot("old", ["192.0.2.2"])
        self.c.operations._received_favorites([{"ip": "192.0.2.2", "nome": "Switch da matriz"}], None)
        self.c.operations.showFavorites(True)
        self.assertEqual(self.c.table.records[0]["nome"], "Switch da matriz")
        self.assertEqual(self.c.table.records[0]["status"], "Sem observação nesta coleta")

    def test_inventory_from_another_environment_cannot_be_favorited_silently(self):
        self.c.devices = [{"ip": "192.0.2.2", "nome": "SW"}]
        self.c._refresh()
        self.c.selectRow(0)
        self.c._inventory_context = NetworkContext.for_scan("", environment_label="Filial", environment_confirmed=True).snapshot("old", ["192.0.2.2"])
        self.c.operations.repository = Mock()
        self.c.operations.toggleFavorite()
        self.c.operations.repository.toggle_favorite.assert_not_called()

    def live_device(self):
        self.c.devices = [{"ip": "192.0.2.2", "nome": "PC-LAB", "tipo": "Estação", "mac": "00:11:22:33:44:55"}]
        self.c._inventory_context = NetworkContext.for_scan("", environment_label="Matriz", environment_confirmed=True).snapshot("current", ["192.0.2.2"])
        self.c._refresh()
        self.c.selectRow(0)
        self.c.operations.windows = Mock()
        self.c.operations.windows.request.return_value = {"accepted": True, "note": "Solicitação aceita; conclusão não confirmada"}

    def test_power_requires_confirmation_and_cancel_does_not_call_windows(self):
        self.live_device()
        self.assertTrue(self.c.operations.preparePower("shutdown"))
        self.c.operations.windows.request.assert_not_called()
        self.c.operations.discardPower()
        self.c.operations.confirmPower(60, "TI")
        self.c.operations.windows.request.assert_not_called()

    def test_changed_target_cancels_confirmation_without_retargeting(self):
        self.live_device()
        self.assertTrue(self.c.operations.preparePower("reboot"))
        self.c._data["selected"]["ip"] = "192.0.2.3"
        self.c.operations.confirmPower(60, "TI")
        self.c.operations.windows.request.assert_not_called()

    def test_power_and_abort_use_only_the_reviewed_target(self):
        self.live_device()
        self.assertTrue(self.c.operations.preparePower("reboot"))
        def immediate(key, operation, callback):
            callback(operation(), None)
        with patch.object(self.c, "_async", side_effect=immediate):
            self.c.operations.confirmPower(60, "Manutenção")
            request = self.c.operations.windows.request.call_args.args[0]
            self.assertEqual(request, {"ip": "192.0.2.2", "action": "reboot", "delay": 60, "message": "Manutenção"})
            self.assertTrue(self.c.operations.state["canAbortPower"])
            self.c.operations.abortPower()
            self.assertEqual(self.c.operations.windows.request.call_args.args[0], {"ip": "192.0.2.2", "action": "abort"})

    def test_new_environment_invalidates_cancel_destination(self):
        self.live_device()
        self.assertTrue(self.c.operations.preparePower("shutdown"))
        self.c.setEnvironmentName("Filial")
        self.assertFalse(self.c.operations.state["canAbortPower"])
        self.c.operations.confirmPower(60, "TI")
        self.c.operations.abortPower()
        self.c.operations.windows.request.assert_not_called()

    def test_shares_list_only_valid_disk_paths_and_open_requires_enumerated_name(self):
        self.live_device()
        self.c.operations.openWindows()
        self.c.operations.windows.request.return_value = {"shares": [{"name": "Publico", "type": 0, "remark": "Arquivos"},
            {"name": "IPC$", "type": 3}, {"name": "evil/path", "type": 0}], "note": "Enumeração, sem teste de acesso"}
        with patch.object(self.c, "_async", side_effect=lambda key, operation, callback: callback(operation(), None)):
            self.c.operations.queryShares()
        self.assertEqual([r["path"] for r in self.c.operations.state["shares"]], ["\\\\192.0.2.2\\Publico"])
        with patch("ip_scanner_helper.presentation.operations_controller.subprocess.Popen") as launch:
            self.c.operations.openShare("not-enumerated")
            launch.assert_not_called()
            self.c.operations.openShare("Publico")
            launch.assert_called_once_with(["explorer.exe", "\\\\192.0.2.2\\Publico"])

    def test_user_search_preserves_source_and_does_not_change_device_category(self):
        self.live_device()
        self.c.operations._apply_users("192.0.2.2", {"users": [{"username": "carlos.silva", "domain": "EMPRESA", "state": "Ativa"}], "source": "WTS"})
        self.c.search("carlos.silva")
        self.c._refresh()
        self.assertEqual(self.c.table.rowCount(), 1)
        self.assertEqual(self.c.devices[0]["tipo"], "Estação")
        self.assertEqual(self.c.devices[0]["usuarios_origem"], "WTS")
