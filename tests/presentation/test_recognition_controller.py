import json
from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock
from copy import deepcopy

from PySide6.QtCore import QCoreApplication

from ip_scanner_helper.bootstrap import create_desktop_services
from ip_scanner_helper.domain.network_context import NetworkContext
from ip_scanner_helper.infrastructure.operations_store import OperationsStore
from ip_scanner_helper.presentation.qt_controller import ScannerController


class RecognitionControllerTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.store = OperationsStore(self.folder / "operations.db")
        service = SimpleNamespace(events=Queue(), cancel=Mock(), start=Mock(return_value="scan"))
        self.c = ScannerController(service=service, desktop=create_desktop_services(), operations_repository=self.store, auto_discover=False)
        self.addCleanup(self.c.close)
        self.c._async = lambda key, function, callback: callback(function(), None)
        self.c.setEnvironmentName("Matriz")
        self.c.recognition._timer.stop()
        self.c.operations._environment_timer.stop()
        self.c.recognition._load()
        self.c.devices = [dict(ip="192.0.2.1", nome="Dispositivo ativo", tipo="Dispositivo não identificado",
                               mac="00:11:22:33:44:55", origem_mac="ARP atual")]
        self.c._inventory_context = NetworkContext.for_scan("192.0.2.1", environment_label="Matriz", environment_confirmed=True).snapshot("scan", ["192.0.2.1"])
        self.c._refresh()
        self.c.selectRow(0)

    def save(self, name="Firewall da matriz", index=1):
        self.c.recognition.openEditor()
        self.assertTrue(self.c.recognition.state["editorOpen"])
        self.c.recognition.save(name, index)

    def test_saved_category_updates_table_topology_and_exports_but_not_observations(self):
        self.save()
        self.assertEqual(self.c.table.records[0]["tipo"], "Firewall")
        node = self.c.topologySnapshot()["nodes"][0]
        self.assertEqual((node["tipo"], node["icon"]), ("Firewall", "router"))
        self.assertEqual(self.c.devices[0]["tipo"], "Dispositivo não identificado")
        path = self.folder / "export.json"
        self.c.export_to(path, "json")
        row = json.loads(path.read_text(encoding="utf-8"))[0]
        self.assertEqual((row["tipo"], row["tipo_detectado"]), ("Firewall", "Dispositivo não identificado"))
        self.assertEqual(OperationsStore(self.store.path).list_device_labels("Matriz")[0]["category"], "Firewall")

    def test_printer_and_router_have_the_correct_topology_groups(self):
        self.save("Impressora recepção", 7)
        node = self.c.topologySnapshot()["nodes"][0]
        self.assertEqual((node["category"], node["icon"]), ("printers", "printer"))
        self.save("Roteador", 2)
        self.assertEqual(self.c.topologySnapshot()["nodes"][0]["tipo"], "Roteador")

    def test_restoring_automatic_removes_the_saved_entry(self):
        self.save()
        self.save("", 0)
        self.assertEqual(self.store.list_device_labels("Matriz"), [])
        self.assertEqual(self.c.table.records[0]["nome"], "Dispositivo ativo")

    def test_other_environment_and_history_do_not_receive_current_labels(self):
        self.save()
        self.c._data["viewMode"] = "history"
        self.c._refresh()
        self.assertEqual(self.c.table.records[0]["tipo"], "Dispositivo não identificado")
        self.c._data["viewMode"] = "inventory"
        self.c.setEnvironmentName("Filial")
        self.c.recognition._timer.stop()
        self.c.operations._environment_timer.stop()
        self.c.recognition._load()
        self.assertEqual(self.c.table.records[0]["tipo"], "Dispositivo não identificado")

    def test_changed_mac_stops_the_label_from_applying(self):
        self.save()
        self.c.devices[0]["mac"] = "00:11:22:33:44:66"
        self.c._refresh()
        self.assertEqual(self.c.table.records[0]["tipo"], "Dispositivo não identificado")

    def test_selection_changed_since_editor_opened_does_not_save(self):
        self.c.recognition.openEditor()
        self.c._selected_ip = "192.0.2.2"
        self.c.recognition.save("Outro", 1)
        self.assertEqual(self.store.list_device_labels("Matriz"), [])

    def test_missing_environment_opens_editor_but_requires_explicit_association_to_save(self):
        self.c.setEnvironmentName("")
        self.c.recognition.openEditor()
        self.assertTrue(self.c.recognition.state["editorOpen"])
        self.assertTrue(self.c.recognition.state["needsEnvironment"])
        self.c.recognition.save("Apelido", 1)
        self.assertEqual(self.store.list_device_labels("Matriz"), [])

    def unnamed_collection(self):
        self.c.setEnvironmentName("")
        self.c._session = "unnamed"
        self.c._inventory_context = NetworkContext.for_scan("192.0.2.1").snapshot("unnamed", ["192.0.2.1"])
        self.c._refresh()
        self.c.selectRow(0)

    def test_unnamed_collection_can_save_alias_without_rescan_or_rewriting_context(self):
        self.unnamed_collection()
        original = deepcopy(self.c._inventory_context)
        self.c.recognition.openEditor()
        self.c.recognition.save("Firewall conhecido", 1, "Rede principal")
        self.assertEqual(self.c.table.records[0]["nome"], "Firewall conhecido")
        self.assertEqual(self.c.topologySnapshot()["nodes"][0]["tipo"], "Firewall")
        self.assertEqual(self.c.state["environmentName"], "Rede principal")
        self.assertEqual(self.store.list_device_labels("Rede principal")[0]["name"], "Firewall conhecido")
        self.assertEqual(self.c._inventory_context, original)
        self.assertEqual(self.c.devices[0]["nome"], "Dispositivo ativo")
        self.c.service.start.assert_not_called()

    def test_manual_association_is_not_reused_by_another_unnamed_session(self):
        self.unnamed_collection()
        self.c.recognition.openEditor()
        self.c.recognition.save("Apelido", 1, "Rede principal")
        self.c._session = "another"
        self.c._inventory_context = NetworkContext.for_scan("192.0.2.1").snapshot("another", ["192.0.2.1"])
        self.c._refresh()
        self.assertEqual(self.c.table.records[0]["nome"], "Dispositivo ativo")
        self.c._inventory_context = NetworkContext.for_scan("192.0.2.1", environment_label="Rede principal", environment_confirmed=True).snapshot("another", ["192.0.2.1"])
        self.c._refresh()
        self.assertEqual(self.c.table.records[0]["nome"], "Apelido")

    def test_alias_after_association_stays_separate_from_other_environment_and_history(self):
        self.unnamed_collection()
        self.c.recognition.openEditor()
        self.c.recognition.save("Apelido", 1, "Rede principal")
        self.c._data["viewMode"] = "history"
        self.c._refresh()
        self.assertEqual(self.c.table.records[0]["nome"], "Dispositivo ativo")
        self.c._data["viewMode"] = "inventory"
        self.c.setEnvironmentName("Filial")
        self.c.recognition._timer.stop()
        self.c.recognition._load()
        self.assertEqual(self.c.table.records[0]["nome"], "Dispositivo ativo")
        self.assertEqual(self.store.list_device_labels("Filial"), [])

    def test_failed_save_does_not_associate_an_unnamed_inventory(self):
        self.unnamed_collection()
        original = deepcopy(self.c._inventory_context)
        self.c.recognition.openEditor()
        self.c._async = lambda key, function, callback: callback(None, "simulado")
        self.c.recognition.save("Apelido", 1, "Rede principal")
        self.assertEqual(self.c.state["environmentName"], "")
        self.assertEqual(self.c._inventory_context, original)
        self.assertIsNone(self.c.recognition._association)
        self.assertTrue(self.c.recognition.state["editorOpen"])
        self.assertFalse(self.c.recognition.state["busy"])

    def test_changed_context_while_association_save_is_running_does_not_rebind_new_inventory(self):
        self.unnamed_collection()
        self.c.recognition.openEditor()
        pending = []
        self.c._async = lambda key, function, callback: pending.append((function, callback))
        self.c.recognition.save("Apelido", 1, "Rede principal")
        self.c._session = "another"
        self.c._inventory_context = NetworkContext.for_scan("192.0.2.1").snapshot("another", ["192.0.2.1"])
        operation, completed = pending[0]
        completed(operation(), None)
        self.assertEqual(self.c.state["environmentName"], "")
        self.assertEqual(self.c.recognition.records(self.c.devices)[0]["nome"], "Dispositivo ativo")
