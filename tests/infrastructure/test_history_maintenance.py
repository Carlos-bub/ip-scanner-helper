from contextlib import contextmanager, closing
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ip_scanner_helper.infrastructure.history_store import SqliteHistoryStore, HistoryStoreError
from tests.history_fixtures import snapshot


class HistoryMaintenanceStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "inventory.db"
        self.store = SqliteHistoryStore(self.path, clock=lambda: datetime(2026, 10, 28, 12, tzinfo=timezone.utc))
        self.store.initialize()
        self.old = snapshot("old", started_at="2026-01-01T12:00:00+00:00", finished_at="2026-01-01T12:00:02+00:00")
        self.store.save_session(self.old)
        self.store.save_session(snapshot("recent"))
        self.store.save_reservation("lab-a", "192.0.2.2", "Crítico", ["Andar 3"])

    def test_preview_is_read_only_and_prune_backs_up_before_deletion(self):
        before = self.path.read_bytes()
        plan = self.store.maintenance_preview("prune", 90)
        self.assertEqual(plan["count"], 1)
        self.assertEqual(self.path.read_bytes(), before)
        result = self.store.maintain("prune", 90, plan["revision"])
        self.assertEqual(result["deleted"], 1)
        self.assertIsNone(self.store.load_session("old"))
        self.assertIsNotNone(self.store.load_session("recent"))
        self.assertEqual(len(self.store.list_reservations("lab-a")), 1)
        backup = SqliteHistoryStore(Path(result["backup"]))
        self.assertIsNotNone(backup.load_session("old"))
        self.assertEqual(backup.list_reservations("lab-a")[0]["tags"], ["Andar 3"])
        again = self.store.maintain("prune", 90)
        self.assertEqual(again["deleted"], 0)
        self.assertEqual(again["backup"], "")

    def test_reset_requires_current_preview_and_preserves_reservations(self):
        with self.assertRaises(ValueError):
            self.store.maintain("reset")
        preview = self.store.maintenance_preview("reset")
        self.store.save_session(snapshot("new"))
        with self.assertRaises(HistoryStoreError):
            self.store.maintain("reset", 0, preview["revision"])
        self.assertEqual(len(self.store.list_sessions()), 3)
        preview = self.store.maintenance_preview("reset")
        result = self.store.maintain("reset", 0, preview["revision"])
        self.assertEqual(result["deleted"], 3)
        self.assertEqual(self.store.list_sessions(), [])
        self.assertEqual(len(self.store.list_reservations("lab-a")), 1)
        self.assertEqual(len(SqliteHistoryStore(Path(result["backup"])).list_sessions()), 3)

    def test_running_sessions_are_never_aged_out_or_reset(self):
        self.store.save_session(snapshot("running", status="running", finished_at=None, started_at="2020-01-01T00:00:00+00:00"))
        self.store.maintain("prune", 30)
        self.assertIsNotNone(self.store.load_session("running"))
        plan = self.store.maintenance_preview("reset")
        with self.assertRaises(HistoryStoreError):
            self.store.maintain("reset", 0, plan["revision"])
        self.assertIsNotNone(self.store.load_session("recent"))

    def test_crossing_expiry_boundary_invalidates_preview_without_deleting_extra_sessions(self):
        value = snapshot("boundary", started_at="2026-07-30T11:00:00+00:00", finished_at="2026-07-30T12:00:00+00:00")
        self.store.save_session(value)
        plan = self.store.maintenance_preview("prune", 90)
        self.assertEqual(plan["count"], 1)
        self.store._clock = lambda: datetime(2026, 10, 28, 12, 0, 1, tzinfo=timezone.utc)
        with self.assertRaises(HistoryStoreError):
            self.store.maintain("prune", 90, plan["revision"])
        self.assertIsNotNone(self.store.load_session("old"))
        self.assertIsNotNone(self.store.load_session("boundary"))

    def test_backup_or_space_failure_keeps_all_data(self):
        with patch.object(self.store, "_backup_locked", side_effect=OSError("simulado")), self.assertRaises(OSError):
            self.store.maintain("prune", 90)
        with patch("ip_scanner_helper.infrastructure.history_store.shutil.disk_usage", return_value=SimpleNamespace(free=0)):
            with self.assertRaises(HistoryStoreError):
                self.store.maintain("prune", 90)
        self.assertIsNotNone(self.store.load_session("old"))

    def test_delete_failure_rolls_back_and_backup_remains_recoverable(self):
        transaction = self.store._transaction
        @contextmanager
        def failing(connection):
            with transaction(connection):
                yield
                raise OSError("simulado após DELETE")
        with patch.object(self.store, "_transaction", failing), self.assertRaises(OSError):
            self.store.maintain("prune", 90)
        self.assertIsNotNone(self.store.load_session("old"))
        self.assertEqual(len(list(self.path.parent.glob("inventory.pre-prune-*.sqlite"))), 1)

    def test_vacuum_reclaims_space_and_preserves_logical_content(self):
        large = snapshot("large")
        large["devices"][0]["evidencias"] = ["x" * 5000] * 40
        self.store.save_session(large)
        plan = self.store.maintenance_preview("reset")
        self.store.maintain("reset", 0, plan["revision"])
        self.store.save_session(snapshot("after"))
        before = self.store.database_info()
        result = self.store.maintain("vacuum")
        self.assertLess(result["size_after"], before["size_bytes"])
        self.assertIsNotNone(self.store.load_session("after"))
        self.assertEqual(len(self.store.list_reservations("lab-a")), 1)
        self.assertTrue(Path(result["backup"]).is_file())

    def test_noncooperating_sqlite_transaction_blocks_maintenance(self):
        with closing(sqlite3.connect(self.path)) as connection:
            connection.execute("BEGIN IMMEDIATE")
            with self.assertRaises(HistoryStoreError):
                self.store.maintain("prune", 90)
            connection.rollback()
        self.assertIsNotNone(self.store.load_session("old"))

    def test_last_records_are_environment_scoped_and_exclude_later_sessions(self):
        selected = snapshot("selected", devices=[], started_at="2026-10-01T12:00:00+00:00", finished_at="2026-10-01T12:00:02+00:00")
        self.store.save_session(selected)
        other = snapshot("other", started_at="2026-09-29T12:00:00+00:00", finished_at="2026-09-29T12:00:02+00:00")
        other["network_context"]["environment_id"] = "lab-b"
        self.store.save_session(other)
        context = self.store.address_context("selected")
        self.assertEqual(context["observations"], {"192.0.2.1": self.old["started_at"]})
        self.assertEqual(len(context["reservations"]), 1)
        anonymous = snapshot("anonymous", devices=[])
        anonymous["network_context"]["environment_confirmed"] = False
        anonymous["network_context"]["environment_reusable"] = False
        self.store.save_session(anonymous)
        self.assertEqual(self.store.address_context("anonymous")["observations"], {})
