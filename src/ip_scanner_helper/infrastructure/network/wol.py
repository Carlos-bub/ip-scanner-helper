"""UDP broadcast sender for Wake-on-LAN Magic Packets."""

from ipaddress import IPv4Address
import socket

from ip_scanner_helper.domain.wol import build_magic_packet, normalize_wol_mac


def send_wake_on_lan(mac: str, ip: str | None = None, *, ports: tuple[int, ...] = (9, 7)) -> str:
    """Send a Wake-on-LAN Magic Packet to global and directed /24 broadcast addresses."""
    normalized = normalize_wol_mac(mac)
    packet = build_magic_packet(normalized)
    targets = ["255.255.255.255"]
    if isinstance(ip, str) and ip.strip():
        try:
            addr = IPv4Address(ip.strip())
            if not addr.is_multicast and not addr.is_unspecified and not addr.is_loopback:
                octets = str(addr).split(".")
                directed = f"{octets[0]}.{octets[1]}.{octets[2]}.255"
                if directed not in targets:
                    targets.append(directed)
        except ValueError:
            pass

    sent = False
    last_error: OSError | None = None
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(1.0)
        for target in targets:
            for port in ports:
                try:
                    sock.sendto(packet, (target, int(port)))
                    sent = True
                except OSError as exc:
                    last_error = exc
    if not sent and last_error is not None:
        raise last_error
    return normalized
