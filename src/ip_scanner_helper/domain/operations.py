"""Validated operational targets, independent of transport and presentation."""

from ipaddress import IPv4Address
import re

from ip_scanner_helper.domain.network_context import NetworkContext


def remote_address(value):
    if not isinstance(value, str):
        raise ValueError("Informe um destino IPv4 explícito.")
    address = IPv4Address(value)
    if address.is_unspecified or address.is_multicast or address.is_loopback or address.is_reserved:
        raise ValueError("O destino deve ser outro equipamento IPv4 unicast.")
    return str(address)


def environment_key(label):
    return NetworkContext.named_environment_id(label)


def share_path(ip, name):
    ip = remote_address(ip)
    if not isinstance(name, str) or not 1 <= len(name) <= 80 or name in (".", "..") or re.search(r'[\\/:*?"<>|\x00-\x1f]', name):
        raise ValueError("Nome de compartilhamento inválido.")
    return f"\\\\{ip}\\{name}"


def power_request(ip, operation, delay, message):
    ip = remote_address(ip)
    if operation not in ("shutdown", "reboot"):
        raise ValueError("Ação de energia inválida.")
    if isinstance(delay, bool) or not isinstance(delay, int) or not 30 <= delay <= 600:
        raise ValueError("Escolha uma contagem de 30 a 600 segundos.")
    if not isinstance(message, str) or not 1 <= len(message.strip()) <= 240 or any(ord(c) < 32 for c in message):
        raise ValueError("Informe uma mensagem de 1 a 240 caracteres, em uma linha.")
    return {"ip": ip, "action": operation, "delay": delay, "message": message.strip()}
