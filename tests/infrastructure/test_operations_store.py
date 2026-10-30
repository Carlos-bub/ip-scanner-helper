import gc
import sqlite3
import tempfile
from pathlib import Path
import unittest

from ip_scanner_helper.infrastructure.operations_store import OperationsStore


class OperationsStoreTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(gc.collect)
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "operations.db"
        self.store = OperationsStore(self.path)

    def test_favorites_survive_reopening_and_are_isolated_by_environment(self):
        self.store.toggle_favorite("Matriz", "192.0.2.1", "Gateway")
        self.assertEqual(OperationsStore(self.path).list_environments(), ["Matriz"])
        self.assertEqual(self.store.list_favorites("Filial"), [])
        rows = OperationsStore(self.path).list_favorites("Matriz")
        self.assertEqual([(r["ip"], r["nome"]) for r in rows], [("192.0.2.1", "Gateway")])
        self.store.toggle_favorite("Filial", "192.0.2.1", "Roteador filial")
        self.store.toggle_favorite("Matriz", "192.0.2.1", "Gateway")
        self.assertEqual(self.store.list_favorites("Matriz"), [])
        self.assertEqual(len(self.store.list_favorites("Filial")), 1)
        self.assertEqual(self.store.list_environments(), ["Filial"])

    def test_manual_labels_are_independent_from_favorites_and_other_networks(self):
        self.store.save_device_label("Matriz", "192.0.2.1", "Firewall", "Firewall", "00:11:22:33:44:55")
        self.store.toggle_favorite("Matriz", "192.0.2.1", "Gateway")
        self.store.toggle_favorite("Matriz", "192.0.2.1", "Gateway")
        self.assertEqual(self.store.list_environments(), ["Matriz"])
        self.assertEqual(self.store.list_device_labels("Filial"), [])
        self.store.save_device_label("Filial", "192.0.2.1", "Impressora", "Impressora")
        self.store.save_device_label("Matriz", "192.0.2.1", "", "")
        self.assertEqual(self.store.list_device_labels("Matriz"), [])
        self.assertEqual(self.store.list_environments(), ["Filial"])
        self.assertEqual(self.store.list_device_labels("Filial")[0]["category"], "Impressora")

    def test_invalid_manual_category_does_not_create_a_database(self):
        with self.assertRaises(ValueError):
            self.store.save_device_label("Matriz", "192.0.2.1", "Firewall", "Inválida")
        self.assertFalse(self.path.exists())

    def test_unknown_database_is_preserved(self):
        conn = sqlite3.connect(self.path)
        try:
            conn.execute("CREATE TABLE unrelated(value TEXT)")
            conn.commit()
        finally:
            conn.close()
        original = self.path.read_bytes()
        with self.assertRaises(ValueError):
            self.store.toggle_favorite("Matriz", "192.0.2.1", "Gateway")
        self.assertEqual(self.path.read_bytes(), original)

    def test_bad_environment_or_address_does_not_create_database(self):
        for label, ip in (("", "192.0.2.1"), ("Matriz", "127.0.0.1"), ("Matriz", "invalid")):
            with self.subTest(label=label, ip=ip), self.assertRaises(ValueError):
                self.store.toggle_favorite(label, ip, "Teste")
        self.assertFalse(self.path.exists())
