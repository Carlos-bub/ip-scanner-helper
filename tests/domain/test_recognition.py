from copy import deepcopy
from unittest import TestCase

from ip_scanner_helper.domain.recognition import apply_labels, device_label, category_batch, category_origin


class RecognitionTests(TestCase):
    def test_category_batch_requires_current_mac_and_captures_expected_registration(self):
        saved = dict(device_label("192.0.2.2", "Apelido preservado", "Estação", "00:11:22:33:44:55"), updated_at="stamp")
        device = dict(ip=saved["ip"], mac=saved["mac"], origem_mac="ARP atual")
        update = category_batch([device], [saved])[0]
        self.assertEqual(update["expected"]["name"], "Apelido preservado")
        self.assertEqual(update["mac"], saved["mac"])
        with self.assertRaisesRegex(ValueError, "MAC"):
            category_batch([dict(device, origem_mac="Cache ARP")], [saved])
        self.assertEqual(category_batch([dict(ip="192.0.2.3")], [])[0]["mac"], "")

    def test_category_origin_distinguishes_a_manual_name_from_a_manual_category(self):
        device = dict(ip="192.0.2.1", tipo="Switch", confianca="Alta")
        name_only = apply_labels([device], [device_label(device["ip"], "Meu switch", "")])[0]
        self.assertEqual(category_origin(name_only), "Automática")
        explicit = apply_labels([device], [device_label(device["ip"], "", "Firewall")])[0]
        self.assertEqual(category_origin(explicit), "Manual")

    def test_explicit_category_and_alias_preserve_the_automatic_result(self):
        original = dict(ip="192.0.2.1", nome="Dispositivo ativo", tipo="Dispositivo não identificado")
        before = deepcopy(original)
        row = apply_labels([original], [device_label(original["ip"], "Firewall principal", "Firewall")])[0]
        self.assertEqual((row["nome"], row["tipo"], row["confianca"]), ("Firewall principal", "Firewall", "Manual"))
        self.assertEqual((row["nome_detectado"], row["tipo_detectado"]), (before["nome"], before["tipo"]))
        self.assertEqual(original, before)
        self.assertIn("associação por IP", row["identification_note"])

    def test_saved_mac_requires_a_current_match_not_a_cache_hit(self):
        label = device_label("192.0.2.1", "Impressora", "Impressora", "00:11:22:33:44:55")
        for mac, source in (("00:11:22:33:44:66", "ARP atual"), ("00:11:22:33:44:55", "Cache ARP"), ("Desconhecido", "Não disponível")):
            row = apply_labels([dict(ip=label["ip"], nome="Dispositivo ativo", mac=mac, origem_mac=source)], [label])[0]
            self.assertEqual(row["nome"], "Dispositivo ativo")
            self.assertIn("não aplicado", row["identification_note"])
        row = apply_labels([dict(ip=label["ip"], mac="00-11-22-33-44-55", origem_mac="ARP atual")], [label])[0]
        self.assertEqual(row["tipo"], "Impressora")

    def test_manual_category_does_not_create_devices_or_apply_to_another_address(self):
        label = device_label("192.0.2.1", "Firewall", "Firewall")
        self.assertEqual(apply_labels([], [label]), [])
        self.assertNotIn("tipo", apply_labels([dict(ip="192.0.2.2")], [label])[0])

    def test_name_only_does_not_infer_a_role_from_user_text(self):
        device = dict(ip="192.0.2.1", tipo="Dispositivo não identificado")
        row = apply_labels([device], [device_label(device["ip"], "Servidor financeiro", "")])[0]
        self.assertEqual(row["tipo"], "Dispositivo não identificado")

    def test_invalid_records_are_rejected(self):
        for name, category, mac in (("x\ny", "Switch", ""), ("x" * 121, "Switch", ""),
                                    ("Teste", "Categoria inválida", ""), ("Teste", "Switch", "FF:FF:FF:FF:FF:FF")):
            with self.subTest(name=name), self.assertRaises(ValueError):
                device_label("192.0.2.1", name, category, mac)
