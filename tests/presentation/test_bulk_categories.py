from copy import deepcopy
from pathlib import Path
from queue import Queue
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from PySide6.QtCore import QCoreApplication

from ip_scanner_helper.bootstrap import create_desktop_services
from ip_scanner_helper.domain.network_context import NetworkContext
from ip_scanner_helper.infrastructure.operations_store import OperationsStore
from ip_scanner_helper.presentation.qt_controller import ScannerController


class BulkCategoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repository = OperationsStore(Path(folder.name) / "operations.db")
        network = SimpleNamespace(events=Queue(), running=False, cancel=Mock(), start=Mock(return_value="scan"))
        self.c = ScannerController(network, create_desktop_services(), operations_repository=self.repository, auto_discover=False)
        self.addCleanup(self.c.close)

        def immediate(key, operation, callback):
            try:
                result = operation()
            except Exception:
                callback(None, "Fixture")
            else:
                callback(result, None)

        self.immediate = immediate
        self.c._async = immediate
        self.c.setEnvironmentName("Rede de exemplo")
        self.c.recognition._timer.stop()
        self.c.operations._environment_timer.stop()
        self.c.recognition._load()
        self.c.devices = [dict(ip=f"192.0.2.{index}", nome=f"1234{index}-SETOR", tipo="Dispositivo não identificado",
                               mac=f"00:11:22:33:44:{index:02X}", origem_mac="ARP atual") for index in (1, 2, 3)]
        self.c._session = "fixture"
        self.c._inventory_context = NetworkContext.for_scan("192.0.2.1-192.0.2.3", environment_label="Rede de exemplo",
            environment_confirmed=True).snapshot("fixture", [row["ip"] for row in self.c.devices])
        self.c._refresh()

    def select_all(self):
        self.c.bulkCategories.setActive(True)
        self.c.bulkCategories.selectVisible()

    def test_batch_category_updates_table_map_export_and_keeps_observations(self):
        original = deepcopy(self.c.devices)
        self.select_all()
        self.c.bulkCategories.openEditor()
        self.c.bulkCategories.save(6, "")
        self.assertEqual({row["tipo"] for row in self.c.table.records}, {"Estação"})
        self.assertEqual({row["tipo"] for row in self.c.topologySnapshot()["nodes"]}, {"Estação"})
        self.assertEqual(self.c.devices, original)
        self.assertEqual(len(self.repository.list_device_labels("Rede de exemplo")), 3)
        self.assertEqual(self.c.bulkCategories.state["count"], 0)
        self.c.selectRow(0)
        self.assertEqual(self.c.state["selected"]["category_origin"], "Manual")
        self.assertEqual(self.c.state["selected"]["tipo_detectado"], "Dispositivo não identificado")

    def test_filter_prunes_hidden_selection_and_select_visible_only_changes_matches(self):
        self.select_all()
        self.c.search("12342-")
        self.assertEqual(self.c.bulkCategories.state["selectedIps"], ["192.0.2.2"])
        self.c.bulkCategories.openEditor()
        self.c.bulkCategories.save(6, "")
        rows = self.repository.list_device_labels("Rede de exemplo")
        self.assertEqual([row["ip"] for row in rows], ["192.0.2.2"])
        self.c.search("")
        self.c.quality("Categoria não identificada")
        self.assertEqual(len(self.c.table.records), 2)

    def test_cancel_and_new_session_discard_review_without_writing(self):
        self.select_all()
        self.c.bulkCategories.openEditor()
        self.c.bulkCategories.cancel()
        self.c.bulkCategories.save(6, "")
        self.assertEqual(self.repository.list_device_labels("Rede de exemplo"), [])
        self.c.bulkCategories.openEditor()
        self.c._session = "next"
        self.c._refresh()
        self.c.bulkCategories.save(6, "")
        self.assertEqual(self.c.bulkCategories.state["count"], 0)
        self.assertEqual(self.repository.list_device_labels("Rede de exemplo"), [])

    def test_automatic_restoration_preserves_aliases(self):
        self.repository.save_device_label("Rede de exemplo", "192.0.2.1", "Meu computador", "Estação", "00:11:22:33:44:01")
        self.c.recognition._load()
        self.select_all()
        self.c.bulkCategories.openEditor()
        self.c.bulkCategories.save(0, "")
        self.assertEqual(self.c.table.records[0]["nome"], "Meu computador")
        self.assertEqual(self.c.table.records[0]["tipo"], "Dispositivo não identificado")
        self.c.selectRow(0)
        self.assertEqual(self.c.state["selected"]["category_origin"], "Automática")

    def test_unnamed_inventory_can_be_explicitly_associated_without_new_scan(self):
        self.c.setEnvironmentName("")
        self.c._session = "unnamed"
        self.c._inventory_context = NetworkContext.for_scan("").snapshot("unnamed", [row["ip"] for row in self.c.devices])
        self.c._refresh()
        original_context = deepcopy(self.c._inventory_context)
        self.select_all()
        self.c.bulkCategories.openEditor()
        self.assertTrue(self.c.bulkCategories.state["needsEnvironment"])
        self.c.bulkCategories.save(6, "Rede confirmada")
        self.assertEqual(len(self.repository.list_device_labels("Rede confirmada")), 3)
        self.assertEqual(self.c._inventory_context, original_context)
        self.assertEqual({row["tipo"] for row in self.c.table.records}, {"Estação"})

    def test_old_mac_conflict_blocks_review_and_history_is_read_only(self):
        self.repository.save_device_label("Rede de exemplo", "192.0.2.1", "Equipamento antigo", "Switch", "00:11:22:33:44:99")
        self.c.recognition._load()
        self.select_all()
        self.c.bulkCategories.openEditor()
        self.assertFalse(self.c.bulkCategories.state["editorOpen"])
        self.c._data["viewMode"] = "history"
        self.c._refresh()
        self.assertFalse(self.c.bulkCategories.state["available"])
        self.assertEqual(self.c.bulkCategories.state["count"], 0)

    def test_without_current_mac_category_is_saved_as_reviewed_ip_association(self):
        self.c.devices[0]["origem_mac"] = "Cache ARP"
        self.c._refresh()
        self.c.bulkCategories.setActive(True)
        self.c.bulkCategories.toggle("192.0.2.1")
        self.c.bulkCategories.openEditor()
        self.assertIn("associação por IP", self.c.bulkCategories.state["note"])
        self.c.bulkCategories.save(6, "")
        saved = self.repository.list_device_labels("Rede de exemplo")[0]
        self.assertEqual(saved["mac"], "")
        self.assertEqual(self.c.table.records[0]["tipo"], "Estação")
        self.assertIn("associação por IP", self.c.table.records[0]["identification_note"])

    def test_associating_unnamed_inventory_preserves_existing_alias_in_chosen_environment(self):
        self.repository.save_device_label("Rede confirmada", "192.0.2.1", "Apelido anterior", "", "00:11:22:33:44:01")
        self.c.setEnvironmentName("")
        self.c._session = "unnamed"
        self.c._inventory_context = NetworkContext.for_scan("").snapshot("unnamed", [row["ip"] for row in self.c.devices])
        self.c._refresh()
        self.select_all()
        self.c.bulkCategories.openEditor()
        self.c.bulkCategories.save(6, "Rede confirmada")
        self.assertEqual(self.c.table.records[0]["nome"], "Apelido anterior")
        self.assertEqual(self.c.table.records[0]["tipo"], "Estação")

    def test_unobserved_favorites_cannot_be_included_in_batch(self):
        self.c.operations._received_favorites([dict(ip="192.0.2.1", nome="Observado"), dict(ip="192.0.2.90", nome="Sem observação")], None)
        self.c.operations.showFavorites(True)
        self.select_all()
        self.assertEqual(self.c.bulkCategories.state["selectedIps"], ["192.0.2.1"])

    def test_stale_registration_rolls_back_and_releases_busy_state(self):
        self.select_all()
        self.c.bulkCategories.openEditor()
        self.repository.save_device_label("Rede de exemplo", "192.0.2.2", "Concorrente", "Switch")
        self.c.bulkCategories.save(6, "")
        self.assertFalse(self.c.bulkCategories.busy)
        self.assertEqual(len(self.repository.list_device_labels("Rede de exemplo")), 1)
        self.assertEqual(self.repository.list_device_labels("Rede de exemplo")[0]["category"], "Switch")

    def test_writing_blocks_new_scans_and_environment_changes(self):
        self.select_all()
        self.c.bulkCategories.openEditor()
        pending = []
        self.c._async = lambda *args: pending.append(args)
        self.c.bulkCategories.save(6, "")
        self.assertTrue(self.c.bulkCategories.busy)
        self.c.setEnvironmentName("Outro ambiente")
        self.assertEqual(self.c.state["environmentName"], "Rede de exemplo")
        with self.assertRaises(ValueError):
            self.c._prepare_scan("public", 2, 20)
        self.assertTrue(self.c.scheduler._busy())
        self.assertFalse(self.c.environments.state["canModify"])
        self.c._async = self.immediate
        pending[0][2](None, "Fixture")
