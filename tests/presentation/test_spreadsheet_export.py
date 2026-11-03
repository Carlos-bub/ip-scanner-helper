import csv
import json
from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PySide6.QtCore import QCoreApplication

from ip_scanner_helper.application.scan_service import ScanEvent
from ip_scanner_helper.bootstrap import create_desktop_services
from ip_scanner_helper.presentation.qt_controller import ScannerController
from tests.history_fixtures import snapshot


class SpreadsheetExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.service = SimpleNamespace(events=Queue(), running=False, start=Mock(return_value="scan"), cancel=Mock())
        self.c = ScannerController(self.service, create_desktop_services(), auto_discover=False)
        self.addCleanup(self.c.close)

    def finish(self, devices):
        for device in devices:
            self.service.events.put(ScanEvent("scan", "device", {"device": device}))
        self.service.events.put(ScanEvent("scan", "finished", dict(completed=self.c.state["total"],
            total=self.c.state["total"], errors=0, cancelled=False, limited_targets=0)))
        self.c.poll()

    def rows(self):
        path = self.folder / "inventory.csv"
        self.c.export_to(path, "csv")
        with path.open(encoding="utf-8-sig", newline="") as file:
            return list(csv.DictReader(file, delimiter=";"))

    def test_full_24_remains_exported_after_target_edit_and_filters(self):
        self.c.setTarget("192.0.2.0/24")
        self.c.startScan("public", 2)
        self.finish([dict(ip="192.0.2.2", nome="Estação", fabricante="Exemplo"),
                     dict(ip="192.0.2.10", nome=" =HYPERLINK(1)", coleta_completa=False, status="Identificação incompleta")])
        self.c.setTarget("198.51.100.1-198.51.100.3")
        self.c.search("nao-existe")
        self.c.operations.showFavorites(True)
        self.assertEqual(self.c.table.rowCount(), 0)
        rows = self.rows()
        self.assertEqual([row["ip"] for row in rows], [f"192.0.2.{value}" for value in range(1, 255)])
        self.assertEqual(rows[1]["nome"], "Estação")
        self.assertTrue(rows[9]["nome"].startswith("'"))
        self.assertEqual(rows[9]["status"], "Identificação incompleta")
        self.assertTrue(all(value == "" for key, value in rows[2].items() if key != "ip"))
        self.assertEqual(len(self.c.devices), 2)

    def test_zero_responses_can_be_exported_through_the_save_dialog(self):
        self.c.setTarget("192.0.2.1-192.0.2.3")
        self.c.startScan("public", 1)
        self.finish([])
        self.assertTrue(self.c.state["canExportCsv"])
        path = self.folder / "silent.csv"
        with patch("ip_scanner_helper.presentation.qt_controller.QFileDialog.getSaveFileName",
                   return_value=(str(path), "")) as dialog:
            self.c.export("csv")
        dialog.assert_called_once()
        with path.open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.DictReader(file, delimiter=";"))
        self.assertEqual([row["ip"] for row in rows], ["192.0.2.1", "192.0.2.2", "192.0.2.3"])
        self.assertTrue(all(value == "" for row in rows for key, value in row.items() if key != "ip"))

    def test_history_uses_its_own_targets_including_noncontiguous_addresses(self):
        value = snapshot("saved", devices=[])
        value["targets"] = ["192.0.2.2", "192.0.2.90"]
        self.c._load_history(value)
        self.c.setTarget("198.51.100.0/24")
        self.assertEqual([row["ip"] for row in self.rows()], ["192.0.2.2", "192.0.2.90"])

    def test_favorites_only_export_the_addresses_actually_scanned(self):
        self.c.setEnvironmentName("Laboratório")
        self.c.operations._received_favorites([dict(ip="192.0.2.2", nome="Cadastro antigo"),
                                               dict(ip="192.0.2.90", nome="Outra identificação antiga")], None)
        self.c.operations.scanFavorites("public", 2, 20)
        self.finish([dict(ip="192.0.2.2", nome="Nome observado")])
        rows = self.rows()
        self.assertEqual([row["ip"] for row in rows], ["192.0.2.2", "192.0.2.90"])
        self.assertEqual(rows[0]["nome"], "Nome observado")
        self.assertEqual(rows[1]["nome"], "")

    def test_new_scan_replaces_scope_reset_clears_it_and_json_stays_observations_only(self):
        self.c.setTarget("192.0.2.1-192.0.2.3")
        self.c.startScan("public", 1)
        self.finish([dict(ip="192.0.2.2", nome="PC-LAB")])
        path = self.folder / "inventory.json"
        self.c.export_to(path, "json")
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), [dict(ip="192.0.2.2", nome="PC-LAB")])
        self.c.setTarget("198.51.100.1")
        self.c.startScan("public", 1)
        self.finish([])
        self.assertEqual([row["ip"] for row in self.rows()], ["198.51.100.1"])
        self.c._maintenance_completed("reset")
        self.assertFalse(self.c.state["canExportCsv"])
        with patch("ip_scanner_helper.presentation.qt_controller.QFileDialog.getSaveFileName") as dialog:
            self.c.export("csv")
        dialog.assert_not_called()
