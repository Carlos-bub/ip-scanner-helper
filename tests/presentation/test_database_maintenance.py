from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
from threading import Event
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PySide6.QtCore import QCoreApplication

from ip_scanner_helper.application.history_service import HistoryService
from ip_scanner_helper.infrastructure.history_store import SqliteHistoryStore
from ip_scanner_helper.presentation.qt_controller import ScannerController
from tests.history_fixtures import snapshot


class DatabaseMaintenanceControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = SqliteHistoryStore(Path(self.directory.name) / "inventory.db")
        self.store.initialize()
        self.store.save_session(snapshot("old", started_at="2020-01-01T00:00:00+00:00", finished_at="2020-01-01T00:00:02+00:00"))
        self.store.save_reservation("lab-a", "192.0.2.2", "Crítico", ["Andar 3"])
        self.service = HistoryService(self.store)
        self.addCleanup(self.service.close)
        self.scan = SimpleNamespace(events=Queue(), running=False, start=Mock(), cancel=Mock())
        self.controller = ScannerController(self.scan, SimpleNamespace(), auto_discover=False, history_service=self.service)
        self.addCleanup(self.controller.close)
        self.history = self.controller.history
        self.wait(lambda: self.history.state["canMaintain"])

    def wait(self, predicate):
        deadline = time.monotonic() + 5
        while not predicate() and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(.005)
        self.assertTrue(predicate(), self.history.state)

    def preview(self, action):
        self.history.previewMaintenance(action)
        self.wait(lambda: bool(self.history.state["maintenancePreview"]))

    def test_cancel_preserves_data_and_reset_clears_memory_but_not_reservations(self):
        c = self.controller
        c.devices = snapshot()["devices"]
        c._refresh()
        self.preview("reset")
        self.history.cancelMaintenance()
        self.assertEqual(len(self.store.list_sessions()), 1)
        self.assertEqual(len(c.devices), 1)
        self.preview("reset")
        c.scheduler.policy.arm(15)
        self.history.confirmMaintenance()
        self.assertEqual(c.scheduler.state["phase"], "paused")
        self.wait(lambda: self.history.state["canMaintain"])
        self.assertEqual(c.devices, [])
        self.assertEqual(c.table.rowCount(), 0)
        self.assertEqual(self.store.list_sessions(), [])
        self.assertEqual(len(self.store.list_reservations("lab-a")), 1)
        self.assertTrue(list(self.store.path.parent.glob("inventory.pre-reset-*.sqlite")))
        self.assertEqual(c.preferences_snapshot().observation_aging_days, 15)

    def test_preview_becomes_invalid_after_database_changes(self):
        self.preview("reset")
        self.store.save_session(snapshot("new"))
        self.history.confirmMaintenance()
        self.wait(lambda: self.history.state["canMaintain"])
        self.assertEqual(len(self.store.list_sessions()), 2)
        self.assertIn("não concluída", self.history.state["maintenanceStatus"])

    def test_automatic_retention_is_opt_in_idle_and_once_per_day(self):
        c = self.controller
        self.history._retention_due = 0
        self.history.poll()
        self.assertIsNotNone(self.store.load_session("old"))
        c.applyPreferences({"history_retention_days": 90})
        c._data["l2Busy"] = True
        self.history.poll()
        self.assertIsNotNone(self.store.load_session("old"))
        c._data["l2Busy"] = False
        c.scheduler.policy.arm(15)
        self.history.poll()
        self.wait(lambda: self.history.state["canMaintain"])
        self.assertIsNone(self.store.load_session("old"))
        self.assertTrue(c.scheduler.policy.active, "Expurgo automático não deve pausar a agenda")
        self.store.save_session(snapshot("old-again", started_at="2020-01-01T00:00:00+00:00", finished_at="2020-01-01T00:00:02+00:00"))
        self.history.poll()
        self.assertIsNotNone(self.store.load_session("old-again"))

    def test_maintenance_blocks_manual_scan_and_restore_until_worker_finishes(self):
        entered, release = Event(), Event()
        original = self.store.maintain
        def delayed(*args):
            entered.set()
            release.wait(3)
            return original(*args)
        with patch.object(self.store, "maintain", side_effect=delayed):
            try:
                self.history.vacuum()
                self.assertTrue(entered.wait(2))
                self.assertTrue(self.history.state["blocking"])
                self.assertFalse(self.history.state["canRestore"])
                self.controller.setTarget("192.0.2.1")
                self.controller.startScan("synthetic", 1)
                self.scan.start.assert_not_called()
            finally:
                release.set()
            self.wait(lambda: self.history.state["canMaintain"])

    def test_aging_preserves_no_response_state_and_reservation(self):
        self.store.save_session(snapshot("selected", devices=[]))
        self.history.selectSession("selected")
        self.wait(lambda: not self.history.state["busy"])
        self.history.showAddresses()
        self.wait(lambda: len(self.history.state["addressRows"]) == 3)
        rows = self.history.state["addressRows"]
        self.assertEqual(rows[0]["stateCode"], "no_response")
        self.assertTrue(rows[0]["aged"])
        self.assertEqual(rows[1]["stateCode"], "reserved")
        self.assertFalse(rows[1]["aged"])
        self.assertNotIn("livre", rows[0]["state"].casefold())
