from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from PySide6.QtCore import QCoreApplication

from ip_scanner_helper.application.history_service import HistoryService
from ip_scanner_helper.bootstrap import create_desktop_services
from ip_scanner_helper.domain.operations import environment_key
from ip_scanner_helper.infrastructure.environment_store import SqliteEnvironmentStore
from ip_scanner_helper.infrastructure.history_store import SqliteHistoryStore
from ip_scanner_helper.infrastructure.operations_store import OperationsStore
from ip_scanner_helper.presentation.qt_controller import ScannerController
from tests.infrastructure.test_environment_store import environment_snapshot


class EnvironmentControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.history = SqliteHistoryStore(self.folder / "inventory.db")
        self.history.initialize()
        self.history.save_session(environment_snapshot("matrix", "Matriz"))
        self.history.save_session(environment_snapshot("branch", "Filial"))
        self.operations = OperationsStore(self.folder / "operations.db")
        self.repository = SqliteEnvironmentStore(self.history, self.operations)
        self.service = HistoryService(self.history, environments=self.repository)
        network = SimpleNamespace(events=Queue(), running=False, start=Mock(), cancel=Mock())
        self.c = ScannerController(network, create_desktop_services(), history_service=self.service,
                                   operations_repository=self.operations, auto_discover=False)
        self.addCleanup(self.c.close)
        self.wait(lambda: len(self.c.environments.state["rows"]) == 2 and self.c.environments.state["canModify"])
        self.key = environment_key("Matriz")

    def wait(self, predicate):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            self.app.processEvents()
            self.c.poll()
            self.c.history.poll()
            if predicate():
                return
            time.sleep(.005)
        self.fail(str(self.c.environments.state))

    def test_archive_clears_selection_and_restore_returns_to_selector(self):
        self.c.setEnvironmentName("Matriz")
        self.wait(lambda: self.c.environments.state["canModify"])
        self.c.environments.select(self.key)
        self.c.environments.setArchived(True)
        self.wait(lambda: self.c.environments.is_archived("Matriz") and self.c.environments.state["canModify"])
        self.assertEqual(self.c.state["environmentName"], "")
        self.assertNotIn("Matriz", self.c.operations.state["environmentOptions"])
        self.assertIsNotNone(self.history.load_session("matrix"))
        self.c.environments.setArchived(False)
        self.wait(lambda: not self.c.environments.is_archived("Matriz") and self.c.environments.state["canModify"])
        self.assertIn("Matriz", self.c.operations.state["environmentOptions"])

    def test_confirmation_requires_exact_name_and_cancellation_preserves_data(self):
        self.c.environments.select(self.key)
        self.c.environments.previewDeletion()
        self.wait(lambda: bool(self.c.environments.state["preview"]) and self.c.environments.state["canModify"])
        self.c.environments.confirmDeletion("Filial")
        self.assertIsNotNone(self.history.load_session("matrix"))
        self.c.environments.cancelDeletion()
        self.c.environments.confirmDeletion("Matriz")
        self.assertIsNotNone(self.history.load_session("matrix"))

    def test_delete_clears_loaded_inventory_and_cannot_resave_deleted_snapshot(self):
        self.c._load_history(self.history.load_session("matrix"))
        self.c.history._loaded = self.history.load_session("matrix")
        self.c.environments.select(self.key)
        self.c.environments.previewDeletion()
        self.wait(lambda: bool(self.c.environments.state["preview"]) and self.c.environments.state["canModify"])
        self.c.environments.confirmDeletion("Matriz")
        self.wait(lambda: len(self.c.environments.state["rows"]) == 1 and self.c.environments.state["canModify"])
        self.assertEqual(self.c.devices, [])
        self.assertIsNone(self.c.history._loaded)
        self.c.history.inventory_updated([])
        self.assertIsNone(self.history.load_session("matrix"))
        self.assertIsNotNone(self.history.load_session("branch"))

    def test_scan_and_pending_history_write_block_environment_mutations(self):
        self.c.environments.select(self.key)
        self.c._data["scanning"] = True
        self.assertFalse(self.c.environments.state["canModify"])
        self.c.environments.setArchived(True)
        self.c.environments.previewDeletion()
        self.assertEqual(self.c.environments.state["preview"], {})
        self.assertFalse(self.c.environments.is_archived("Matriz"))
        self.c._data["scanning"] = False

    def test_archived_environment_cannot_be_scanned_by_typing_its_name(self):
        self.c.environments.select(self.key)
        self.c.environments.setArchived(True)
        self.wait(lambda: self.c.environments.is_archived("Matriz") and self.c.environments.state["canModify"])
        self.c.setEnvironmentName("Matriz")
        with self.assertRaisesRegex(ValueError, "arquivado"):
            self.c._prepare_scan("public", 2, 20)

    def test_changed_data_after_preview_returns_error_and_preserves_environment(self):
        self.c.environments.select(self.key)
        self.c.environments.previewDeletion()
        self.wait(lambda: bool(self.c.environments.state["preview"]) and self.c.environments.state["canModify"])
        self.history.save_reservation(self.key, "192.0.2.2", "Novo", [])
        self.c.environments.confirmDeletion("Matriz")
        self.wait(lambda: not self.c.environments.state["busy"])
        self.assertIn("não concluída", self.c.environments.state["status"])
        self.assertIsNotNone(self.history.load_session("matrix"))

    def test_deleting_other_environment_preserves_selection_and_clears_stale_comparison(self):
        branch = self.history.load_session("branch")
        self.c._load_history(branch)
        self.c.history._loaded = branch
        self.c.history._session_received(branch)
        self.c.history._data.update(view="diff", diffRows=[{"before": "Matriz"}])
        self.c.environments.select(self.key)
        self.c.environments.previewDeletion()
        self.wait(lambda: bool(self.c.environments.state["preview"]) and self.c.environments.state["canModify"])
        self.c.environments.confirmDeletion("Matriz")
        self.wait(lambda: len(self.c.environments.state["rows"]) == 1 and self.c.environments.state["canModify"])
        self.assertEqual(self.c.history._loaded["id"], "branch")
        self.assertEqual(self.c.history._selected["id"], "branch")
        self.assertEqual(self.c.history.state["diffRows"], [])
        self.assertEqual(self.c.devices, branch["devices"])
