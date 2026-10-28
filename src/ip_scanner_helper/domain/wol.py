"""Wake-on-LAN (IEEE 802.3) Magic Packet validation and construction."""

import re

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
