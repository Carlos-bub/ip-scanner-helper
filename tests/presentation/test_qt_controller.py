"""Desktop presentation contracts; all data and service events are local."""

from pathlib import Path
from dataclasses import replace
from datetime import datetime
from queue import Queue
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication, QModelIndex, QPersistentModelIndex, Qt

from ip_scanner_helper.domain.interfaces import LocalInterface
from ip_scanner_helper.domain.wol import build_magic_packet, normalize_wol_mac
from ip_scanner_helper.bootstrap import create_desktop_services
from ip_scanner_helper.application.scan_service import ScanEvent
from ip_scanner_helper.infrastructure.network.wol import send_wake_on_lan
from ip_scanner_helper.presentation.qt_controller import ScannerController


class FakeService:
    def __init__(self):
        self.events = Queue()
        self.cancelled = False
        self.options = None

    def start(self, targets, options):
        self.targets, self.options = list(targets), options
        return "current"

    def cancel(self):
        self.cancelled = True


class QtControllerTests(unittest.TestCase):
    def test_finished_scan_summary_uses_inventory_even_with_search_hiding_rows(self):
        c = self.live()
        c.setTarget("192.0.2.10")
        c.startScan("public", 1, 20)
        c.search("nao-existe")
        c.service.events.put(ScanEvent("current", "device", {"device": {
            "ip": "192.0.2.10", "nome": "Dispositivo ativo", "tipo": "Dispositivo não identificado"}}))
        c.service.events.put(ScanEvent("current", "finished", {
            "completed": 1, "total": 1, "errors": 0, "cancelled": False, "limited_targets": 0}))
        c.poll()
        self.assertEqual(c.state["visibleCount"], 0)
        self.assertIn("Equipamentos com resposta confirmada: 1", c.state["scanSummary"])
        self.assertIn("Sem nome obtido: 1", c.state["scanSummary"])
        c.startScan("public", 1, 20)
        self.assertEqual(c.state["scanSummary"], "")

    def test_drawio_save_dialog_exports_editable_xml_with_the_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "rede.drawio"
            with patch("ip_scanner_helper.presentation.qt_controller.QFileDialog.getSaveFileName",
                       return_value=(str(destination), "")) as dialog:
                self.controller.export("drawio")
            self.assertIn("*.drawio *.xml", dialog.call_args.args[3])
            document = destination.read_text(encoding="utf-8")
            self.assertIn("<mxfile", document)
            self.assertIn("192.0.2.11", document)

    def test_target_timeout_is_captured_in_immutable_options(self):
        c = self.live()
        c.startScan("public", 4, 5.0)
        self.assertEqual(self.service.options.timeouts.target_s, 5.0)
        c.startScan("public", 4, 40.0)
        self.assertEqual(self.service.options.timeouts.target_s, 5.0)

    def test_budget_limited_result_keeps_specific_status_and_reports_unconfirmed_targets(self):
        c = self.live()
        c.startScan("public", 4)
        limited = dict(c.devices[0]) if c.devices else {"ip": "192.0.2.1", "nome": "Dispositivo ativo"}
        limited.update(coleta_completa=False, motivo_coleta_incompleta="tempo", status="Limite por IP atingido; identificação incompleta")
        self.service.events.put(ScanEvent("current", "device", {"device": limited}))
        self.service.events.put(ScanEvent("current", "incomplete", {"ip": "192.0.2.1", "reason": limited["status"]}))
        self.service.events.put(ScanEvent("current", "incomplete", {"ip": "192.0.2.2", "reason": "Presença não confirmada; coleta limitada pelo tempo disponível"}))
        self.service.events.put(ScanEvent("current", "finished", {"completed": 2, "total": 2, "errors": 0, "cancelled": False, "limited_targets": 2}))
        c.poll()
        self.assertEqual(c.state["limitedCount"], 2)
        self.assertEqual(c.state["errorCount"], 0)
        self.assertEqual(c.state["status"], "Concluída com coletas incompletas")
        self.assertEqual(c.devices[0]["status"], limited["status"])
        self.assertIn("192.0.2.2", c.state["limitedTargetsText"])
        self.assertEqual(c.table.rowCount(), 1)

    @classmethod
    def setUpClass(cls):
        cls.application = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.service = FakeService()
        self.controller = ScannerController(demo=True, service=self.service, desktop=create_desktop_services())
        self.addCleanup(self.controller.close)

    def live(self):
        self.controller.demo = False
        self.controller._data["demo"] = False
        return self.controller

    def test_demo_does_not_discover_interfaces_or_start_workers(self):
        c = self.controller
        c.refreshInterfaces()
        c.startScan("public", 32)
        self.assertFalse(c._jobs)
        self.assertIsNone(self.service.options)
        self.assertEqual(c.table.rowCount(), 6)
        self.assertFalse(c.state["detailsOpen"])

    def test_single_selection_keeps_details_closed_and_tracks_ip_through_sort(self):
        c = self.controller
        c.selectRow(1)
        self.assertEqual(c.state["selectedIp"], "192.0.2.10")
        self.assertFalse(c.state["detailsOpen"])
        c.openDetails()
        c.sortColumn(0)
        self.assertTrue(c.state["detailsOpen"])
        self.assertEqual(c.state["selected"]["ip"], "192.0.2.10")
        c.closeDetails()
        self.assertFalse(c.state["detailsOpen"])

    def test_filter_hiding_selection_closes_details(self):
        c = self.controller
        c.selectRow(1)
        c.openDetails()
        c.search("443")
        self.assertEqual(c.table.rowCount(), 2)
        self.assertEqual(c.state["selectedIp"], "")
        self.assertFalse(c.state["detailsOpen"])

    def test_quality_and_category_compose_and_keep_inventory_metrics(self):
        c = self.controller
        c.quality("Sem nome")
        self.assertEqual(c.table.rowCount(), 1)
        self.assertEqual(c.table.records[0]["ip"], "192.0.2.14")
        c.category("Infraestrutura")
        self.assertEqual(c.table.rowCount(), 0)
        self.assertEqual(c.state["deviceCount"], 6)

    def test_required_columns_survive_configuration_and_roles_match_ip(self):
        c = self.controller
        c.setColumn("ip", False)
        c.setColumn("nome", False)
        c.setColumn("portas", True)
        self.assertEqual(c.table.columns[0][0], "ip")
        self.assertEqual(c.table.columns[1][0], "nome")
        index = c.table.index(0, 0)
        self.assertEqual(c.table.data(index), "192.0.2.2")
        self.assertEqual(c.table.data(index, c.table.IpRole), "192.0.2.2")
        self.assertEqual(c.table.data(index, c.table.KeyRole), "ip")
        self.assertIsNone(c.table.data(QModelIndex()))
        self.assertEqual(c.table.headerData(0, Qt.Horizontal), "Endereço IP")

    def test_invalid_target_keeps_previous_inventory_and_shows_notice(self):
        c = self.live()
        notices = []
        c.notice.connect(lambda title, text: notices.append(text))
        c.setTarget("192.168.0.0/8")
        c.startScan("public", 32)
        self.assertIsNone(self.service.options)
        self.assertEqual(c.table.rowCount(), 6)
        self.assertEqual(len(notices), 1)

    def test_scan_options_are_captured_and_results_from_old_sessions_discarded(self):
        c = self.live()
        sample = dict(c.devices[0])
        c.setTarget("192.0.2.1-192.0.2.2")
        c.setMode("Rápido")
        c.startScan(" custom ", 8)
        self.assertEqual(self.service.options.community, "custom")
        self.assertEqual(self.service.options.workers, 8)
        self.assertEqual(self.service.options.mode, "Rápido")
        c.setTarget("192.0.2.99")
        self.assertEqual(c.state["target"], "192.0.2.1-192.0.2.2")
        self.service.events.put(ScanEvent("old", "device", {"device": dict(sample, ip="192.0.2.99")}))
        self.service.events.put(ScanEvent("current", "device", {"device": sample}))
        c.poll()
        self.assertEqual([d["ip"] for d in c.devices], [sample["ip"]])

    def test_interrupted_scan_keeps_real_progress_and_errors(self):
        c = self.live()
        c.startScan("public", 4)
        c.stopScan()
        self.assertTrue(self.service.cancelled)
        self.assertTrue(c.state["stopping"])
        self.service.events.put(ScanEvent("current", "error", {"ip": "192.0.2.2", "message": "Falha simulada"}))
        self.service.events.put(ScanEvent("current", "finished", {"completed": 2, "total": 10, "errors": 1, "cancelled": True}))
        c.poll()
        self.assertFalse(c.state["scanning"])
        self.assertEqual(c.state["progress"], .2)
        self.assertEqual(c.state["errorCount"], 1)
        self.assertEqual(c.state["status"], "Interrompida")
        self.assertIn("Falha simulada", c.state["errorsText"])

    def test_interface_discovery_does_not_overwrite_manually_entered_target(self):
        c = self.live()
        c.setTarget("192.0.2.0/29")
        interface = LocalInterface("Ethernet", "10.0.0.2", 24, "10.0.0.1")
        c._received_interfaces([interface], None)
        self.assertEqual(c.state["target"], "192.0.2.0/29")
        c.selectInterface(0)
        self.assertEqual(c.state["target"], "10.0.0.0/24")

    def test_keyboard_selection_stays_in_bounds(self):
        c = self.controller
        self.assertEqual(c.moveSelection(-1), 0)
        for _ in range(10):
            c.moveSelection(1)
        self.assertEqual(c.state["selectedIp"], "192.0.2.14")
        self.assertFalse(c.state["detailsOpen"])

    def test_stale_auxiliary_completion_is_ignored(self):
        c = self.controller
        applied = []
        c._jobs["switch"] = "new"
        c._completions.put(("switch", "old", lambda *args: applied.append(args), [], None))
        c.poll()
        self.assertFalse(applied)

    def test_switch_collection_keeps_evidence_without_claiming_direct_link(self):
        c = self.live()
        c._data["switchIp"] = "192.0.2.2"
        host = c.devices[1]
        c._received_switch([{"nome": "Gi1/0/1", "status": "Link UP", "macs": [host["mac"]],
                             "hosts": [host], "coleta_parcial": True}], None)
        observation = host["switch_observations"][0]
        self.assertFalse(observation["direct_link_confirmed"])
        self.assertEqual(observation["port"], "Gi1/0/1")
        self.assertEqual(observation["source"], "Mapeamento de portas")
        self.assertIsNotNone(datetime.fromisoformat(observation["observed_at"]))
        self.assertIn("parcial", c.state["switchStatus"])
        self.assertEqual(c.state["switchRows"][0]["ip"], host["ip"])

    def test_exports_work_from_filtered_view_and_keep_full_inventory(self):
        c = self.controller
        c.search("IMPRESSORA")
        with tempfile.TemporaryDirectory() as directory:
            for kind in ("csv", "json", "html", "drawio", "xml", "dot"):
                path = Path(directory) / f"inventory.{kind}"
                c.export_to(path, kind)
                content = path.read_text(encoding="utf-8-sig")
                self.assertIn("192.0.2.2", content)
                self.assertIn("192.0.2.14", content)
                self.assertNotIn("__GRAPH_DATA__", content)

    def test_partial_and_final_events_update_one_selected_row_without_reset(self):
        c = self.live()
        sample = dict(c.devices[0])
        c.startScan("public", 2)
        partial = dict(sample, nome="Dispositivo ativo", coleta_completa=False)
        self.service.events.put(ScanEvent("current", "device", {"device": partial}))
        c.poll()
        c.selectRow(0)
        c.openDetails()
        resets, changes = [], []
        c.table.modelReset.connect(lambda: resets.append(True))
        c.table.dataChanged.connect(lambda *args: changes.append(True))
        self.service.events.put(ScanEvent("current", "device", {"device": dict(sample, coleta_completa=True)}))
        self.service.events.put(ScanEvent("current", "finished", {"completed": 1, "total": 1, "errors": 0, "cancelled": False}))
        c.poll()
        self.assertEqual(c.table.rowCount(), 1)
        self.assertEqual(len(c.devices), 1)
        self.assertEqual(c.state["selected"]["nome"], sample["nome"])
        self.assertTrue(c.state["detailsOpen"])
        self.assertFalse(resets)
        self.assertTrue(changes)

    def test_insertions_and_removals_preserve_persistent_model_indexes(self):
        model = self.controller.table
        model.replace([{"ip": "192.0.2.10"}, {"ip": "192.0.2.20"}])
        selected = QPersistentModelIndex(model.index(0, 0))
        resets = []
        model.modelReset.connect(lambda: resets.append(True))
        model.replace([{"ip": "192.0.2.2"}, {"ip": "192.0.2.10"}, {"ip": "192.0.2.20"}, {"ip": "192.0.2.30"}])
        self.assertEqual(selected.row(), 1)
        self.assertEqual(selected.data(), "192.0.2.10")
        model.replace([{"ip": "192.0.2.10"}, {"ip": "192.0.2.30"}])
        self.assertEqual(selected.row(), 0)
        self.assertFalse(resets)

    def test_cancelled_partial_identification_stays_explicit(self):
        c = self.live()
        sample = dict(c.devices[0], coleta_completa=False)
        c.startScan("public", 2)
        self.service.events.put(ScanEvent("current", "device", {"device": sample}))
        self.service.events.put(ScanEvent("current", "finished", {"completed": 0, "total": 1, "errors": 0, "cancelled": True}))
        c.poll()
        self.assertEqual(c.devices[0]["status"], "Identificação interrompida")
        self.assertFalse(c.devices[0]["coleta_completa"])
        self.assertEqual(c.state["progress"], 0)

    def test_wol_rejects_missing_interface_without_starting_discovery(self):
        c = self.live()
        c.selectRow(0)
        c._data["selected"]["mac"] = "00:11:22:33:44:55"
        notices = []
        c.notice.connect(lambda title, text: notices.append(text))
        with patch.object(c, "_async") as worker:
            c.action("wol")
        worker.assert_not_called()
        self.assertFalse(c.state["wolBusy"])
        self.assertTrue(any("Selecione uma interface" in text for text in notices))

    def test_wol_discards_changed_interface_and_late_discovery_after_close(self):
        for change in ("disconnected", "prefix", "selection", "closed"):
            with self.subTest(change=change):
                c = self.live()
                c.selectRow(0)
                c._data["selected"]["mac"] = "00:11:22:33:44:55"
                interface = LocalInterface("Lab", "192.0.2.1", 24, None, "lab")
                c._interfaces = [interface]
                c._data["interfaceIndex"] = 0
                with patch.object(c, "_async") as worker:
                    c.action("wol")
                    checked = worker.call_args.args[2]
                    c.action("wol")
                    self.assertEqual(worker.call_count, 1)
                    interfaces = [interface]
                    if change == "disconnected":
                        interfaces = []
                    elif change == "prefix":
                        interfaces = [replace(interface, prefix=25)]
                    elif change == "selection":
                        c._data["interfaceIndex"] = -1
                    else:
                        c._closed = True
                    checked(interfaces, None)
                    self.assertEqual(worker.call_count, 1)
                    self.assertFalse(c.state["wolBusy"])
                c._closed = False

    def test_wol_send_failure_returns_notice_and_releases_busy_state(self):
        c = self.live()
        c.selectRow(0)
        c._data["selected"]["mac"] = "00:11:22:33:44:55"
        interface = LocalInterface("Lab", "192.0.2.1", 24, None)
        c._interfaces = [interface]
        c._data["interfaceIndex"] = 0
        notices = []
        c.notice.connect(lambda title, text: notices.append((title, text)))
        def failed_send(*args):
            raise OSError("Broadcast bloqueado")
        c.desktop = replace(c.desktop, wake_on_lan=failed_send)
        with patch.object(c, "_async") as worker:
            c.action("wol")
            worker.call_args.args[2]([interface], None)
            operation, finished = worker.call_args.args[1:]
            self.assertTrue(c.state["wolBusy"])
            finished(operation(), None)
        self.assertFalse(c.state["wolBusy"])
        self.assertIn(("Não foi possível executar a ação", "Broadcast bloqueado"), notices)
        self.assertFalse(any(title == "Wake-on-LAN enviado" for title, _ in notices))

    def test_tracert_and_optional_clients_use_validated_ip_and_separate_arguments(self):
        c = self.live()
        c.selectRow(0)
        with patch("ip_scanner_helper.presentation.qt_controller.subprocess.Popen") as popen:
            c.action("tracert")
            self.assertEqual(popen.call_args.args[0], ["cmd.exe", "/k", "tracert", "-d", "192.0.2.2"])
            for tool in ("telnet", "ftp"):
                with self.subTest(tool=tool), patch("ip_scanner_helper.presentation.qt_controller.shutil.which", return_value="C:\\Network Tools\\" + tool + ".exe"):
                    c.action(tool)
                    self.assertEqual(popen.call_args.args[0], ["C:\\Network Tools\\" + tool + ".exe", "192.0.2.2"])
                    self.assertNotIn("shell", popen.call_args.kwargs)
            popen.reset_mock()
            c._data["selected"]["ip"] = "192.0.2.2 & unexpected"
            c.action("tracert")
            popen.assert_not_called()

    def test_missing_optional_clients_report_unavailable_without_launching(self):
        c = self.live()
        c.selectRow(0)
        notices = []
        c.notice.connect(lambda title, text: notices.append((title, text)))
        with patch("ip_scanner_helper.presentation.qt_controller.subprocess.Popen") as popen, \
             patch("ip_scanner_helper.presentation.qt_controller.shutil.which", return_value=None):
            for tool in ("telnet", "ftp"):
                c.action(tool)
            popen.assert_not_called()
        self.assertEqual(len(notices), 2)
        self.assertTrue(all(title == "Ferramenta indisponível" for title, _ in notices))

    def test_quick_actions_and_wake_on_lan_magic_packet(self):
        packet = build_magic_packet("00-11-22-33-44-55")
        self.assertEqual(len(packet), 102)
        self.assertTrue(packet.startswith(b"\xff" * 6))
        self.assertEqual(packet[6:], bytes.fromhex("001122334455") * 16)
        with self.assertRaises(ValueError):
            normalize_wol_mac("FF:FF:FF:FF:FF:FF")
        with self.assertRaises(ValueError):
            normalize_wol_mac("01:00:5E:00:00:01")

        with patch("ip_scanner_helper.infrastructure.network.wol.socket.socket") as mock_sock:
            sock_instance = mock_sock.return_value.__enter__.return_value
            normalized = send_wake_on_lan("00:11:22:33:44:55", "192.0.2.10", LocalInterface("Lab", "192.0.2.1", 24, None))
            self.assertEqual(normalized, "00:11:22:33:44:55")
            self.assertTrue(sock_instance.sendto.called)

        c = self.live()
        c.selectRow(0)
        c._data["selected"]["mac"] = "00:11:22:33:44:55"
        c._data["selected"]["portas"] = "HTTP-Alt(8080) · HTTPS-Alt(8443)"
        notices = []
        c.notice.connect(lambda title, text: notices.append((title, text)))
        wol_calls = []
        interface = LocalInterface("Lab", "192.0.2.1", 24, None)
        c._interfaces = [interface]
        c._data["interfaceIndex"] = 0
        c.desktop = replace(c.desktop, discover_interfaces=lambda: [interface],
                            wake_on_lan=lambda mac, ip, nic: (wol_calls.append((mac, ip, nic)) or mac))
        with patch("ip_scanner_helper.presentation.qt_controller.subprocess.Popen") as popen, \
             patch("ip_scanner_helper.presentation.qt_controller.QDesktopServices.openUrl") as open_url:
            c.action("smb")
            popen.assert_called_with(["explorer.exe", "\\\\192.0.2.2"])
            c.action("http")
            self.assertEqual(open_url.call_args.args[0].toString(), "http://192.0.2.2:8080")
            c.action("https")
            self.assertEqual(open_url.call_args.args[0].toString(), "https://192.0.2.2:8443")
            c.action("wol")
            import time
            deadline = time.monotonic() + 3
            while c.state["wolBusy"] and time.monotonic() < deadline:
                c.poll()
                time.sleep(.005)
            self.assertFalse(c.state["wolBusy"])
            self.assertEqual(wol_calls, [("00:11:22:33:44:55", "192.0.2.2", interface)])
            self.assertTrue(any(title == "Wake-on-LAN enviado" for title, _ in notices))
            self.assertTrue(any("192.0.2.255" in text and "não confirma" in text for _, text in notices))

            with patch("ip_scanner_helper.presentation.qt_controller.shutil.which", return_value="C:\\Tools\\radmin.exe"):
                c.action("radmin")
                popen.assert_called_with(["C:\\Tools\\radmin.exe", "/connect:192.0.2.2:4899"])


if __name__ == "__main__":
    unittest.main()
