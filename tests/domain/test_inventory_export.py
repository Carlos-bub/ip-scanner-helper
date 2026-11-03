from copy import deepcopy
import unittest

from ip_scanner_helper.domain.inventory_export import spreadsheet_rows


class SpreadsheetRowsTests(unittest.TestCase):
    def test_addresses_are_numeric_unique_and_unobserved_rows_only_have_ip(self):
        rows = spreadsheet_rows([{"ip": "192.0.2.10", "nome": "PC-LAB"}],
                                ["192.0.2.10", "192.0.2.2", "192.0.2.1", "192.0.2.2"])
        self.assertEqual([row["ip"] for row in rows], ["192.0.2.1", "192.0.2.2", "192.0.2.10"])
        self.assertEqual(rows[0], {"ip": "192.0.2.1"})
        self.assertEqual(rows[2]["nome"], "PC-LAB")

    def test_partial_observations_and_metadata_are_preserved_without_mutating_input(self):
        devices = [dict(ip="192.0.2.2", nome="Switch", coleta_completa=False, evidencias=["SNMP"],
                        status="Identificação incompleta; tempo de consulta excedido")]
        original = deepcopy(devices)
        rows = spreadsheet_rows(devices, ["192.0.2.1", "192.0.2.2"])
        self.assertEqual(rows[1], devices[0])
        self.assertEqual(devices, original)

    def test_all_silent_targets_remain_ip_only_and_no_scope_does_not_invent_a_range(self):
        self.assertEqual(spreadsheet_rows([], ["192.0.2.2"]), [{"ip": "192.0.2.2"}])
        self.assertEqual(spreadsheet_rows([]), [])
        self.assertEqual(spreadsheet_rows([{"ip": "192.0.2.2"}]), [{"ip": "192.0.2.2"}])

    def test_explicit_scope_does_not_include_observations_from_another_range(self):
        self.assertEqual(spreadsheet_rows([{"ip": "198.51.100.1", "nome": "Outra rede"}],
                                         ["192.0.2.1"]), [{"ip": "192.0.2.1"}])
