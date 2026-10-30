"""Wake-on-LAN (IEEE 802.3) Magic Packet validation and construction."""

import re
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Interface

from ip_scanner_helper.domain.interfaces import LocalInterface

_MAC_PATTERN = re.compile(r"^(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}$")


def normalize_wol_mac(mac: str) -> str:
    """Validate a unicast MAC address and return it in uppercase AA:BB:CC:DD:EE:FF format."""
    if not isinstance(mac, str):
        raise ValueError("Endereço MAC inválido para Wake-on-LAN.")
    cleaned = mac.strip()
    if not _MAC_PATTERN.fullmatch(cleaned):
        raise ValueError("Endereço MAC inválido ou indisponível para Wake-on-LAN.")
    normalized = cleaned.replace("-", ":").upper()
    octets = bytes.fromhex(normalized.replace(":", ""))
    if octets == b"\x00" * 6 or octets == b"\xff" * 6 or (octets[0] & 0x01):
        raise ValueError("Wake-on-LAN requer um endereço MAC unicast válido.")
    return normalized


def build_magic_packet(mac: str) -> bytes:
    """Build the 102-byte IEEE 802.3 Wake-on-LAN Magic Packet (6x 0xFF + 16x MAC)."""
    normalized = normalize_wol_mac(mac)
    mac_bytes = bytes.fromhex(normalized.replace(":", ""))
    return b"\xff" * 6 + mac_bytes * 16


@dataclass(frozen=True)
class WakeTarget:
    mac: str
    source: str
    broadcast: str


def prepare_wake_target(mac: str, ip: str, interface: LocalInterface) -> WakeTarget:
    """Validate an on-link IPv4 target without assuming a /24 or performing I/O."""
    normalized = normalize_wol_mac(mac)
    if not isinstance(interface, LocalInterface):
        raise ValueError("Selecione uma interface de rede antes de usar Wake-on-LAN.")
    if isinstance(interface.prefix, bool) or not isinstance(interface.prefix, int) or not 1 <= interface.prefix <= 30:
        raise ValueError("Wake-on-LAN requer uma sub-rede IPv4 com broadcast (prefixo /1 a /30).")
    local = IPv4Interface(f"{interface.address}/{interface.prefix}")
    target = IPv4Address(ip)
    network = local.network
    for address in (local.ip, target):
        if (address.is_unspecified or address.is_loopback or address.is_multicast
                or address.is_reserved or address in (network.network_address, network.broadcast_address)):
            raise ValueError("Wake-on-LAN requer endereços IPv4 unicast válidos na interface e no destino.")
    if target not in network:
        raise ValueError(f"O destino {target} não pertence à sub-rede {network} da interface selecionada.")
    if target == local.ip:
        raise ValueError("Selecione outro equipamento; o destino é o endereço da própria interface.")
    return WakeTarget(normalized, str(local.ip), str(network.broadcast_address))
