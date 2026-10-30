"""Regressions for ambiguous, conflicting and source-specific observations."""

import unittest

from ip_scanner_helper.domain.classification import UNKNOWN, classify_device, estimate_os_from_ttl


class ClassificationTests(unittest.TestCase):
    def test_explicit_server_and_workstation_descriptions(self):
        cases = (
            ("Windows Server 2022 Standard", "Servidor"),
            ("Software: Windows Version 6.3 (Build 20348 Multiprocessor Free)", "Servidor"),
            ("Windows 11 Pro Workstation", "Estação"),
            ("Software: Windows Version 6.3 (Build 22631 Multiprocessor Free)", "Estação"),
        )
        for description, category in cases:
            with self.subTest(description=description):
                self.assertEqual(classify_device(description, {445, 80})[:2], (category, "Alta"))

    def test_distribution_and_ftp_software_do_not_prove_server_role(self):
        for key, values in {
            "description": ("Debian GNU/Linux", "Red Hat Enterprise Linux", "FreeBSD",
                            "Build 9600", "Windows Version 10.0 (Build 19041)",
                            "Windows Version 10.0 (Build 19042)"),
            "ssh": ("SSH-2.0-OpenSSH_8.9p1 Ubuntu-3ubuntu0.6", "OpenSSH Debian"),
            "ftp": ("220 FileZilla Server", "220 vsftpd", "220 ProFTPD", "Microsoft IIS FTP"),
        }.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    kwargs = {key: value} if key != "description" else {}
                    result = classify_device(value if key == "description" else None, {21, 22, 80}, **kwargs)
                    self.assertEqual(result[:2], (UNKNOWN, "Baixa"))

    def test_short_signatures_require_word_boundaries(self):
        self.assertEqual(classify_device("Windows 11 Pro pilot workstation", {445})[:2], ("Estação", "Alta"))
        for text in ("pilot dashboard", "switching application", "axis analytics", "TP-Link"):
            with self.subTest(text=text):
                self.assertEqual(classify_device(None, {80}, web=text)[0], UNKNOWN)

    def test_explicit_description_beats_ports_and_hostname_hypotheses(self):
        for ports in ({631, 445}, {8000}, {5060}, {1433, 443}):
            with self.subTest(ports=ports):
                self.assertEqual(classify_device("Windows 11 Pro Workstation", ports, name="SRV-LAB")[:2], ("Estação", "Alta"))

    def test_snmp_camera_and_phone_descriptions_are_recognized(self):
        for description, category in (("Hikvision Network Camera", "CFTV"),
                                      ("Yealink SIP-T46U IP Phone", "Telefonia IP")):
            with self.subTest(description=description):
                result = classify_device(description, set())
                self.assertEqual(result[:2], (category, "Alta"))
                self.assertIn("SNMP", result[2])

    def test_device_signatures_across_categories(self):
        for description, category in (("HP LaserJet printer", "Impressora"),
                                      ("Managed switch", "Switch"),
                                      ("MikroTik RouterOS", "Roteador / Firewall"),
                                      ("Wireless access point", "Access Point / Wi-Fi")):
            with self.subTest(description=description):
                self.assertEqual(classify_device(description, set())[:2], (category, "Alta"))

    def test_dedicated_protocols_preserve_their_evidence(self):
        for key, value, category in (("pjl", "LaserJet M404", "Impressora"),
                                     ("onvif", "Câmera ONVIF: Lab", "CFTV")):
            with self.subTest(key=key):
                result = classify_device(None, set(), **{key: value})
                self.assertEqual(result[:2], (category, "Alta"))
                self.assertIn(key.upper(), result[2])

    def test_sip_describes_function_and_does_not_override_explicit_os(self):
        self.assertEqual(classify_device(None, set(), sip="Asterisk")[:2], ("Telefonia IP", "Média"))
        self.assertEqual(classify_device("Windows 11", set(), sip="Softphone")[:2], ("Estação", "Alta"))

    def test_hypervisor_management_interface_is_explicit_evidence(self):
        result = classify_device(None, {443}, web="pve01 - Proxmox Virtual Environment")
        self.assertEqual(result[:2], ("Servidor", "Alta"))
        self.assertIn('Título Web: assinatura "proxmox"', result[2])

    def test_generic_hostname_prefixes_do_not_set_category(self):
        for hostname in ("administracao-01", "apple-01", "admin", "camera-ready", "switching-lab",
                         "colab-01.empresa.local", "service-01", "nasal-01", "important-01",
                         "sweden-01", "20102-mecanica4.rdcblda.com", "20501-SERVSM", "aruba-01"):
            with self.subTest(hostname=hostname):
                self.assertEqual(classify_device(None, set(), name=hostname)[0], UNKNOWN)

    def test_structured_hostname_conventions_preserved(self):
        for hostname, category in (("FIN-PC01", "Estação"),
                                   ("MATRIZ-SRV01", "Servidor"), ("SRV-ARQUIVOS", "Servidor"),
                                   ("SERV-SM", "Servidor"), ("idrac-35WKVG2", "Servidor"),
                                   ("NAS-BACKUP", "Servidor"), ("DC01", "Servidor"),
                                   ("AP-01", "Access Point / Wi-Fi"), ("omadaeap.net", "Access Point / Wi-Fi"),
                                   ("SW24", "Switch"), ("SW-REF20501", "Switch"),
                                   ("CAM-01", "CFTV"), ("BRN001122aabbcc", "Impressora")):
            with self.subTest(hostname=hostname):
                self.assertEqual(classify_device(None, set(), name=hostname)[:2], (category, "Média"))

    def test_hostname_source_is_preserved_and_suffix_is_not_a_role(self):
        result = classify_device(None, set(), dns="PC01.example.local.")
        self.assertEqual(result[:2], ("Estação", "Média"))
        self.assertIn("DNS reverso (PTR)", result[2])
        self.assertEqual(classify_device(None, set(), dns="host.server.example")[0], UNKNOWN)
        self.assertEqual(classify_device(None, set(), name="SRV example")[0], UNKNOWN)

    def test_ports_vendor_and_ttl_cannot_establish_role_even_in_combination(self):
        for vendor in (None, "Dell Inc.", "VMware ESXi", "Intel Corporate", "HP ProCurve",
                       "HPE Aruba Networking", "TP-Link", "Hikvision", "Samsung Electronics", "Asustor Inc."):
            for ports in (set(), {443}, {445, 3389}, {445, 1433}, {515}, {554}, {5060}, {8006}):
                for ttl in (None, 64, 128, 255):
                    with self.subTest(vendor=vendor, ports=ports, ttl=ttl):
                        self.assertEqual(classify_device(None, ports, vendor=vendor, ttl=ttl)[:2], (UNKNOWN, "Baixa"))

    def test_web_titles_and_tls_names_do_not_become_hostnames(self):
        for source in ("web", "ssl_cn"):
            for value in ("SRV-ADMIN", "PC01.example", "SW24", "NAS-BACKUP"):
                with self.subTest(source=source, value=value):
                    self.assertEqual(classify_device(None, {443}, **{source: value})[:2], (UNKNOWN, "Baixa"))
        for title in ("Apache2 Ubuntu Default Page", "Apache2 Debian Default Page"):
            self.assertEqual(classify_device(None, {80}, web=title)[0], UNKNOWN)

    def test_services_do_not_change_explicit_hostname_role(self):
        result = classify_device(None, {445, 443, 1433}, name="PC-LAB", ssh="OpenSSH Ubuntu")
        self.assertEqual(result[:2], ("Estação", "Média"))

    def test_strong_conflicts_are_inconclusive_instead_of_first_match_wins(self):
        for kwargs in ({"description": "Windows 11 Pro", "onvif": "ONVIF camera"},
                       {"description": "Windows 11 Pro", "web": "Proxmox Virtual Environment"},
                       {"description": "Windows 11 Windows Server 2022"}):
            with self.subTest(kwargs=kwargs):
                result = classify_device(ports=set(), **kwargs)
                self.assertEqual(result[:2], (UNKNOWN, "Baixa"))
                self.assertIn("contraditórias", result[2])

    def test_conflicting_hostnames_are_inconclusive_regardless_of_order(self):
        for names in ({"name": "PC-LAB", "netbios": "SRV-LAB"},
                      {"name": "SRV-LAB", "netbios": "PC-LAB"},
                      {"dns": "PC-LAB.example", "netbios": "SRV-LAB"}):
            with self.subTest(names=names):
                self.assertEqual(classify_device(None, set(), **names)[:2], (UNKNOWN, "Baixa"))

    def test_independent_agreeing_sources_are_reported(self):
        result = classify_device("Windows Server 2022", set(), web="Windows Admin Center")
        self.assertEqual(result[:2], ("Servidor", "Alta"))
        self.assertIn("Descrição SNMP", result[2])
        self.assertIn("Título Web", result[2])

    def test_ttl_hypotheses_are_weak_and_never_identify_a_vendor(self):
        for invalid in (None, False, True, 0, -1, 256, 64.0, "128"):
            with self.subTest(ttl=invalid):
                self.assertEqual(estimate_os_from_ttl(invalid), "Não disponível")
                self.assertEqual(classify_device(None, set(), ttl=invalid)[0], UNKNOWN)
        for ttl in (1, 32, 63, 64, 65, 127, 128, 129, 254, 255):
            with self.subTest(ttl=ttl):
                hint = estimate_os_from_ttl(ttl)
                self.assertIn(f"TTL {ttl}", hint)
                self.assertIn("baixa confiança", hint)
                self.assertNotIn("Cisco", hint)
                self.assertEqual(classify_device(None, set(), ttl=ttl)[:2], (UNKNOWN, "Baixa"))
                self.assertEqual(classify_device("Windows Server 2022", set(), ttl=ttl)[:2], ("Servidor", "Alta"))


if __name__ == "__main__":
    unittest.main()
