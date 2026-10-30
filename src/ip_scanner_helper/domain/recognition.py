"""Explicit inventory labels, separate from automatically collected evidence."""

import re

from ip_scanner_helper.domain.operations import remote_address


CATEGORIES = ("", "Firewall", "Roteador", "Switch", "Access Point / Wi-Fi", "Servidor", "Estação",
              "Impressora", "CFTV", "Telefonia IP", "IoT / Smart TV", "Outro")


def normalized_mac(value):
    value = str(value or "").upper().replace("-", ":")
    if not re.fullmatch(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", value):
        return ""
    return value if (int(value[:2], 16) & 1) == 0 and value != "00:00:00:00:00:00" else ""


def device_label(ip, name, category, mac=""):
    ip = remote_address(ip)
    if not isinstance(name, str) or len(name) > 120 or any(ord(c) < 32 or ord(c) == 127 for c in name):
        raise ValueError("Informe um nome de até 120 caracteres, em uma linha.")
    if category not in CATEGORIES:
        raise ValueError("Escolha uma categoria da lista.")
    if mac and not normalized_mac(mac):
        raise ValueError("Endereço MAC inválido.")
    return dict(ip=ip, name=name.strip(), category=category, mac=normalized_mac(mac))


def apply_labels(devices, labels):
    """Apply only to observed rows; a saved MAC must match current ARP evidence."""
    by_ip = {label["ip"]: label for label in labels}
    records = []
    for original in devices:
        device = dict(original)
        label = by_ip.get(device.get("ip"))
        if label:
            expected_mac = label.get("mac", "")
            observed_mac = normalized_mac(device.get("mac")) if device.get("origem_mac") == "ARP atual" else ""
            if expected_mac and expected_mac != observed_mac:
                device["identification_note"] = "Cadastro manual não aplicado: o MAC atual não foi reconfirmado ou mudou."
            else:
                device.update(nome_detectado=device.get("nome", ""), tipo_detectado=device.get("tipo", ""),
                              origem_detectada=device.get("origem", ""), confianca_detectada=device.get("confianca", ""),
                              evidencia_categoria_detectada=device.get("evidencia_categoria", ""),
                              identification_note="Identificação definida pelo usuário neste ambiente; "
                              + ("MAC atual conferido." if expected_mac else "associação por IP, sem confirmação de identidade física."))
                if label["name"]:
                    device.update(nome=label["name"], origem="Nome definido pelo usuário")
                if label["category"]:
                    device.update(tipo=label["category"], confianca="Manual",
                                  evidencia_categoria="Categoria definida pelo usuário neste ambiente")
        records.append(device)
    return records
