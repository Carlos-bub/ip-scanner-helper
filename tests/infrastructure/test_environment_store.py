from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ip_scanner_helper.domain.network_context import NetworkContext
from ip_scanner_helper.domain.operations import environment_key
from ip_scanner_helper.infrastructure.environment_store import SqliteEnvironmentStore
from ip_scanner_helper.infrastructure.history_store import SqliteHistoryStore, HistoryStoreError
from ip_scanner_helper.infrastructure.operations_store import OperationsStore
from tests.history_fixtures import snapshot


def environment_snapshot(identifier, label, **changes):
    value = snapshot(identifier, **changes)
    value["network_context"] = NetworkContext.for_scan("192.0.2.1-192.0.2.3", environment_label=label,
        environment_confirmed=True).snapshot(identifier, value["targets"])
    return value


class EnvironmentStoreTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.history = SqliteHistoryStore(self.folder / "inventory.db")
        self.history.initialize()
        self.operations = OperationsStore(self.folder / "operations.db")
        self.store = SqliteEnvironmentStore(self.history, self.operations)
        for label, identifier in (("Matriz", "matrix"), ("Filial", "branch")):
            self.history.save_session(environment_snapshot(identifier, label))
            self.history.save_reservation(environment_key(label), "192.0.2.2", label, ["Crítico"])
            self.operations.toggle_favorite(label, "192.0.2.2", label)
            self.operations.save_device_label(label, "192.0.2.2", label, "Switch")
        self.key = environment_key("Matriz")

    def test_catalog_includes_history_only_and_reservations_only_environments(self):
        self.history.save_session(environment_snapshot("lab", "Laboratório"))
        self.history.save_reservation("reservation-only", "192.0.2.9", "Reserva", [])
        rows = {row["id"]: row for row in self.store.list_environments()}
        self.assertEqual(set(rows), {self.key, environment_key("Filial"), environment_key("Laboratório"), "reservation-only"})
        self.assertEqual(rows[self.key]["sessionCount"], 1)
        self.assertEqual(rows[self.key]["labelCount"], 1)
        self.assertEqual(rows["reservation-only"]["reservationCount"], 1)

    def test_archive_and_restore_preserve_data_and_persist_across_reopening(self):
        self.store.set_archived(self.key, True)
        self.assertEqual(self.operations.list_environments(), ["Filial"])
        reopened = SqliteEnvironmentStore(self.history, OperationsStore(self.operations.path))
        row = next(row for row in reopened.list_environments() if row["id"] == self.key)
        self.assertTrue(row["archived"])
        self.assertIsNotNone(self.history.load_session("matrix"))
        self.assertEqual(len(self.operations.list_favorites("Matriz")), 1)
        self.assertEqual(len(self.operations.list_device_labels("Matriz")), 1)
        self.assertEqual(len(self.history.list_reservations(self.key)), 1)
        self.store.set_archived(self.key, False)
        self.assertIn("Matriz", self.operations.list_environments())

    def test_deletion_removes_only_selected_environment_and_backs_up_both_databases(self):
        plan = self.store.deletion_preview(self.key)
        for field in ("sessionCount", "reservationCount", "favoriteCount", "labelCount"):
            self.assertEqual(plan[field], 1)
        self.store.set_archived(self.key, True)
        plan = self.store.deletion_preview(self.key)
        result = self.store.delete_environment(self.key, plan["revision"])
        self.assertNotIn(self.key, {row["id"] for row in self.store.list_environments()})
        self.assertIsNone(self.history.load_session("matrix"))
        self.assertIsNotNone(self.history.load_session("branch"))
        self.assertEqual(self.operations.list_favorites("Matriz"), [])
        self.assertEqual(self.operations.list_device_labels("Matriz"), [])
        self.assertEqual(self.history.list_reservations(self.key), [])
        self.assertEqual(len(self.operations.list_favorites("Filial")), 1)
        self.assertEqual(len(self.history.list_reservations(environment_key("Filial"))), 1)
        backup = Path(result["backup"])
        self.assertIsNotNone(SqliteHistoryStore(backup / "inventory.sqlite").load_session("matrix"))
        self.assertEqual(len(OperationsStore(backup / "operations.sqlite").list_favorites("Matriz")), 1)

    def test_reservation_change_invalidates_preview_even_without_count_change(self):
        plan = self.store.deletion_preview(self.key)
        self.history.save_reservation(self.key, "192.0.2.2", "Alterado", ["Nova tag"])
        with self.assertRaises(HistoryStoreError):
            self.store.delete_environment(self.key, plan["revision"])
        self.assertIsNotNone(self.history.load_session("matrix"))
        self.assertEqual(list(self.folder.glob("pre-environment-delete-*")), [])

    def test_label_change_invalidates_preview_and_no_preview_cannot_delete(self):
        plan = self.store.deletion_preview(self.key)
        self.operations.save_device_label("Matriz", "192.0.2.2", "Novo nome", "Switch")
        with self.assertRaises(HistoryStoreError):
            self.store.delete_environment(self.key, plan["revision"])
        with self.assertRaises(ValueError):
            self.store.delete_environment(self.key, "")

    def test_running_session_is_protected_but_other_environment_is_independent(self):
        self.history.save_session(environment_snapshot("running", "Matriz", status="running", finished_at=None))
        plan = self.store.deletion_preview(self.key)
        self.assertEqual(plan["runningCount"], 1)
        with self.assertRaises(HistoryStoreError):
            self.store.delete_environment(self.key, plan["revision"])
        key = environment_key("Filial")
        self.store.delete_environment(key, self.store.deletion_preview(key)["revision"])
        self.assertIsNotNone(self.history.load_session("running"))

    def test_backup_failure_leaves_both_databases_unchanged(self):
        plan = self.store.deletion_preview(self.key)
        with patch.object(self.history, "_backup_locked", side_effect=OSError("Fixture")):
            with self.assertRaises(OSError):
                self.store.delete_environment(self.key, plan["revision"])
        self.assertIsNotNone(self.history.load_session("matrix"))
        self.assertEqual(len(self.operations.list_favorites("Matriz")), 1)

    def test_transaction_failure_rolls_back_history_and_operations_together(self):
        plan = self.store.deletion_preview(self.key)
        with closing(sqlite3.connect(self.operations.path)) as connection:
            connection.execute("CREATE TRIGGER fixture_abort BEFORE DELETE ON device_labels BEGIN SELECT RAISE(ABORT, 'Fixture'); END")
            connection.commit()
        with self.assertRaises(HistoryStoreError):
            self.store.delete_environment(self.key, plan["revision"])
        self.assertIsNotNone(self.history.load_session("matrix"))
        self.assertEqual(len(self.operations.list_favorites("Matriz")), 1)
        self.assertEqual(len(self.operations.list_device_labels("Matriz")), 1)
        self.assertEqual(len(self.history.list_reservations(self.key)), 1)

    def test_unknown_environment_and_invalid_archive_state_preserve_data(self):
        with self.assertRaises(HistoryStoreError):
            self.store.set_archived("unknown", True)
        with self.assertRaises(ValueError):
            self.store.set_archived(self.key, "yes")
        self.assertIsNotNone(self.history.load_session("matrix"))

    def test_second_backup_failure_keeps_data_and_the_first_recovery_copy(self):
        plan = self.store.deletion_preview(self.key)
        connect = sqlite3.connect

        def unavailable(destination, *args, **kwargs):
            if str(destination).endswith("operations.sqlite"):
                raise OSError("Fixture")
            return connect(destination, *args, **kwargs)

        with patch("ip_scanner_helper.infrastructure.environment_store.sqlite3.connect", side_effect=unavailable):
            with self.assertRaises(OSError):
                self.store.delete_environment(self.key, plan["revision"])
        self.assertIsNotNone(self.history.load_session("matrix"))
        self.assertEqual(len(self.operations.list_favorites("Matriz")), 1)
        self.assertEqual(len(list(self.folder.glob("pre-environment-delete-*/inventory.sqlite"))), 1)

    def test_wal_database_is_not_used_for_multi_database_deletion(self):
        plan = self.store.deletion_preview(self.key)
        with closing(sqlite3.connect(self.operations.path)) as connection:
            self.assertEqual(connection.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
        with self.assertRaises(HistoryStoreError):
            self.store.delete_environment(self.key, plan["revision"])
        self.assertIsNotNone(self.history.load_session("matrix"))

    def test_both_databases_remain_locked_during_backup(self):
        plan = self.store.deletion_preview(self.key)
        backup = self.store._backups

        def verify(connection):
            for path, table in ((self.history.path, "sessions"), (self.operations.path, "favorites")):
                with closing(sqlite3.connect(path, timeout=.01)) as writer:
                    with self.assertRaises(sqlite3.OperationalError):
                        writer.execute(f"DELETE FROM {table}")
            return backup(connection)

        with patch.object(self.store, "_backups", side_effect=verify):
            self.store.delete_environment(self.key, plan["revision"])
        self.assertIsNotNone(self.history.load_session("branch"))

    def test_unconfirmed_context_is_not_deleted_as_part_of_a_named_environment(self):
        value = snapshot("unconfirmed")
        value["network_context"] = NetworkContext.for_scan("192.0.2.1-192.0.2.3", environment_id=self.key,
            environment_label="Matriz", environment_confirmed=False).snapshot("unconfirmed", value["targets"])
        self.history.save_session(value)
        plan = self.store.deletion_preview(self.key)
        self.assertEqual(plan["sessionCount"], 1)
        self.store.delete_environment(self.key, plan["revision"])
        self.assertIsNotNone(self.history.load_session("unconfirmed"))
