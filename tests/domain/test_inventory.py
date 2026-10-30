import unittest

from ip_scanner_helper.domain.inventory import (
    device_quick_actions,
    display_name,
    collection_state,
    identity_source,
    inventory_metrics,
    matches_device,
    sorted_devices,
)


class InventoryTests(unittest.TestCase):
    def test_telnet_and_ftp_require_their_observed_ports(self):
        for ports, telnet, ftp in (("SSH(22)", False, False), ("Telnet(23)", True, False),
                                    ("FTP(21)", False, True), ("TCP(23) TCP(21)", True, True)):
            with self.subTest(ports=ports):
                actions = device_quick_actions({"ip": "192.0.2.10", "tipo": "Switch", "portas": ports})
                self.assertEqual(actions["telnet"], telnet)
                self.assertEqual(actions["ftp"], ftp)
                self.assertTrue(actions["tracert"])
        self.assertFalse(any(device_quick_actions({}).values()))

    def test_missing_name_is_distinct_from_identification_in_progress(self):
        device = {"nome": "Dispositivo ativo", "status": "Identificação em andamento"}
        self.assertEqual(display_name(device), "Identificando…")
        device["status"] = "Identificação interrompida"
        self.assertEqual(display_name(device), "Nome não obtido")
        device["nome"] = "Firewall principal"
        self.assertEqual(display_name(device), "Firewall principal")

    def test_unobserved_favorites_are_never_presented_as_confirmed_responses(self):
        device = {"origem": "Cadastro manual de favorito"}
        self.assertEqual(collection_state(device), "Não consultado")
        device["status"] = "Sem resposta nesta coleta"
        self.assertEqual(collection_state(device), "Sem resposta confirmada")
        self.assertEqual(collection_state({"coleta_completa": False}), "Coleta incompleta")

    def test_search_includes_ports_and_ignores_accents(self):
        device = {"nome": "Estação Recepção", "portas": "HTTPS(443)", "tipo": "Estação / Servidor"}
        self.assertTrue(matches_device(device, "recepcao 443"))
        self.assertFalse(matches_device(device, "recepcao 22"))

    def test_incomplete_filters_are_independent_of_vendor(self):
        device = {"nome": "Dispositivo ativo", "mac": "Desconhecido", "tipo": "Dispositivo não identificado", "fabricante": "Apple"}
        for quality in ("Sem nome", "Sem MAC", "Categoria não identificada"):
            self.assertTrue(matches_device(device, quality=quality))
        self.assertEqual(inventory_metrics([device]), {"total": 1, "sem_nome": 1, "sem_mac": 1, "sem_categoria": 1})

    def test_numeric_latency_keeps_unmeasured_last_both_directions(self):
        devices = [{"ip": "a", "latencia": "10 ms"}, {"ip": "b", "latencia": "2 ms"},
                   {"ip": "c", "latencia": "Não medida"}, {"ip": "d", "latencia": "< 1 ms"}]
        self.assertEqual([d["ip"] for d in sorted_devices(devices, "latencia")], ["d", "b", "a", "c"])
        self.assertEqual([d["ip"] for d in sorted_devices(devices, "latencia", True)], ["a", "b", "d", "c"])

    def test_numeric_ip_order(self):
        devices = [{"ip": "192.0.2.10"}, {"ip": "192.0.2.2"}]
        self.assertEqual(sorted_devices(devices)[0]["ip"], "192.0.2.2")

    def test_web_title_is_not_labeled_as_hostname(self):
        label, note = identity_source({"nome": "Web Management", "origem": "Título Web"})
        self.assertEqual(label, "Título da interface Web")
        self.assertIn("não comprova", note)
        mdns_label, mdns_note = identity_source({"nome": "MacBook-Pro.local", "origem": "mDNS (.local)"})
        self.assertEqual(mdns_label, "Nome obtido por mDNS")
        self.assertIn("Multicast DNS", mdns_note)

    def test_category_is_combined_with_quality(self):
        device = {"nome": "Printer", "tipo": "Impressora", "mac": "Desconhecido"}
        self.assertTrue(matches_device(device, category="PRINTER", quality="Sem MAC"))
        self.assertFalse(matches_device(device, category="SWITCH", quality="Sem MAC"))

    def test_workstation_and_server_filters_are_distinct(self):
        workstation = {"nome": "PC-01", "tipo": "Estação"}
        server = {"nome": "SRV-01", "tipo": "Servidor"}
        self.assertTrue(matches_device(workstation, category="ESTACAO"))
        self.assertFalse(matches_device(workstation, category="SERVIDOR"))
        self.assertTrue(matches_device(server, category="SERVIDOR"))
        self.assertFalse(matches_device(server, category="ESTACAO"))

    def test_ambiguous_category_preserves_actions_supported_by_observed_services(self):
        actions = device_quick_actions({"ip": "192.0.2.30", "tipo": "Dispositivo não identificado",
                                        "mac": "00:11:22:33:44:66", "portas": "SMB(445) · RDP(3389)"})
        self.assertTrue(actions["rdp"])
        self.assertTrue(actions["smb"])
        self.assertTrue(actions["wol"])
        self.assertFalse(actions["switchTools"])

    def test_quick_actions_are_contextual_per_category_and_open_ports(self):
        printer = device_quick_actions({
            "ip": "192.0.2.20", "tipo": "Impressora",
            "mac": "00:11:22:33:44:55", "portas": "JetDirect(9100) · HTTP(80)",
        })
        self.assertTrue(printer["http"])
        self.assertTrue(printer["https"])
        self.assertFalse(printer["rdp"])
        self.assertFalse(printer["ssh"])
        self.assertFalse(printer["smb"])
        self.assertFalse(printer["wol"])
        self.assertFalse(printer["switchTools"])

        workstation = device_quick_actions({
            "ip": "192.0.2.30", "tipo": "Estação",
            "mac": "00:11:22:33:44:66", "portas": "SMB(445) · RDP(3389)",
            "snmp_descr": "Não disponível",
        })
        self.assertTrue(workstation["rdp"])
        self.assertTrue(workstation["smb"])
        self.assertTrue(workstation["wol"])
        self.assertFalse(workstation["http"])
        self.assertFalse(workstation["https"])
        self.assertFalse(workstation["ssh"])
        self.assertFalse(workstation["radmin"])
        self.assertFalse(workstation["switchTools"])

        radmin_device = device_quick_actions({
            "ip": "192.0.2.40", "tipo": "Estação",
            "portas": "Radmin(4899)",
        })
        self.assertTrue(radmin_device["radmin"])

        switch = device_quick_actions({
            "ip": "192.0.2.2", "tipo": "Switch",
            "mac": "00:11:22:33:44:77", "portas": "SSH(22) · HTTPS(443)",
        })
        self.assertTrue(switch["http"])
        self.assertTrue(switch["https"])
        self.assertTrue(switch["ssh"])
        self.assertTrue(switch["switchTools"])
        self.assertFalse(switch["rdp"])
        self.assertFalse(switch["smb"])
        self.assertFalse(switch["wol"])
