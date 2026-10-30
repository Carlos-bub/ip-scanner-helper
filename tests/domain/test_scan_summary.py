from unittest import TestCase

from ip_scanner_helper.domain.scan_summary import collection_summary


class ScanSummaryTests(TestCase):
    def finished(self, **overrides):
        return dict(total=10, completed=10, errors=0, limited_targets=0, **overrides)

    def test_all_addresses_processed_does_not_claim_all_hosts_found_or_ips_free(self):
        text = collection_summary([], self.finished())
        self.assertIn("Endereços processados: 10 de 10", text)
        self.assertIn("Equipamentos com resposta confirmada: 0", text)
        self.assertIn("Confira a faixa de IPs", text)
        self.assertIn("isso não comprova que os endereços estão livres", text)

    def test_display_titles_and_certificates_are_not_counted_as_hostnames(self):
        devices = [dict(nome="PC-01", origem="DNS reverso (PTR)", tipo="Estação"),
                   dict(nome="HP LaserJet", origem="Modelo PJL", tipo="Impressora"),
                   dict(nome="Portal", origem="Título Web"),
                   dict(nome="PC-02", origem="Certificado RDP"),
                   dict(nome="Dispositivo ativo"),
                   dict(nome="PC-03", origem="LLMNR", tipo="Estação")]
        text = collection_summary(devices, self.finished())
        self.assertIn("Equipamentos com resposta confirmada: 6", text)
        self.assertIn("Sem nome obtido: 1", text)
        self.assertIn("apenas por título, modelo ou certificado: 3", text)
        self.assertIn("Categoria não identificada: 3", text)

    def test_incomplete_confirmed_hosts_are_not_subtracted_as_silent_targets(self):
        text = collection_summary([dict(nome="Dispositivo ativo", coleta_completa=False)],
                                  {**self.finished(), "limited_targets": 1, "errors": 2})
        self.assertIn("Equipamentos com resposta confirmada: 1", text)
        self.assertIn("Endereços com coleta limitada: 1", text)
        self.assertIn("Falhas de execução: 2", text)
        self.assertIn("Compare um desses IPs isoladamente", text)
        self.assertIn("consulte o log", text)

    def test_cancelled_partial_collection_is_explicit(self):
        text = collection_summary([], {**self.finished(), "completed": 2, "cancelled": True,
                                       "metrics": {"duration_s": 1.75}})
        self.assertIn("Coleta interrompida", text)
        self.assertIn("cobertura desta coleta é parcial", text)
        self.assertIn("Duração da coleta: 1.8 s", text)
        self.assertIn("não testa acesso à internet", text)
