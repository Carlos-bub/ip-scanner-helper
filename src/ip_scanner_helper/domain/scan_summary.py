"""Explain observed collection coverage without inventing a network diagnosis."""

import math

from ip_scanner_helper.domain.inventory import missing_name, normalized, unknown_category


def collection_summary(devices, finished):
    """Summarize the actual inventory, never filtered rows or favorite placeholders."""
    devices = list(devices)
    total, completed = finished["total"], finished["completed"]
    errors, limited = finished.get("errors", 0), finished.get("limited_targets", 0)
    unnamed = sum(missing_name(device) for device in devices)
    alternatives = sum(not missing_name(device) and not any(
        protocol in normalized(device.get("origem", "")) for protocol in ("dns", "snmp", "netbios", "llmnr"))
        for device in devices)
    unknown = sum(unknown_category(device) for device in devices)
    outcome = "Coleta interrompida" if finished.get("cancelled") else "Resultado da coleta"
    lines = [outcome, "", f"Endereços processados: {completed} de {total}",
             f"Equipamentos com resposta confirmada: {len(devices)}",
             f"Sem nome obtido: {unnamed}",
             f"Identificados apenas por título, modelo ou certificado: {alternatives}",
             f"Categoria não identificada: {unknown}"]
    duration = finished.get("metrics", {}).get("duration_s")
    if isinstance(duration, (int, float)) and math.isfinite(duration) and duration >= 0:
        lines.append(f"Duração da coleta: {duration:.1f} s")
    lines.extend(["", f"Endereços com coleta limitada: {limited}", f"Falhas de execução: {errors}",
                  "As limitações também podem afetar equipamentos que responderam."])
    checks = []
    if not devices:
        checks.append("Confira a faixa de IPs, sua conexão e as rotas do Windows, inclusive VPNs. "
                      "Nenhuma resposta foi confirmada; isso não comprova que os endereços estão livres.")
    if unnamed:
        checks.append("Para os nomes ausentes, confira DNS reverso e resolução local no ambiente. "
                      "SNMP só ajuda quando o equipamento oferece o serviço e permite a consulta.")
    if alternatives:
        checks.append("Títulos, modelos e certificados ajudam a reconhecer o equipamento, mas não comprovam o hostname. "
                      "Confira a origem nos detalhes antes de usar o nome como identificação.")
    if limited:
        checks.append("Abra a lista de coletas incompletas para localizar IPs e etapas limitadas. "
                      "Compare um desses IPs isoladamente antes de aumentar os prazos da rede inteira.")
    if errors:
        checks.append("Abra a lista de erros para localizar os endereços afetados e consulte o log da execução.")
    if completed < total:
        checks.append("Nem todos os endereços foram processados; a cobertura desta coleta é parcial.")
    if checks:
        lines.extend(["", "O que verificar", *["• " + check for check in checks]])
    lines.extend(["", "Sem resposta não comprova equipamento desligado ou IP livre. "
                  "Esta coleta não testa acesso à internet nem confirma o funcionamento de impressão."])
    return "\n".join(lines)
