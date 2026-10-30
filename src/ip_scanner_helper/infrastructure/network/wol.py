"""UDP broadcast sender for Wake-on-LAN Magic Packets."""

import socket

from ip_scanner_helper.domain.interfaces import LocalInterface
from ip_scanner_helper.domain.wol import build_magic_packet, prepare_wake_target


def send_wake_on_lan(mac: str, ip: str, interface: LocalInterface, *, ports: tuple[int, ...] = (9, 7)) -> str:
    """Bind the source address and send only to its real subnet's broadcast."""
    target = prepare_wake_target(mac, ip, interface)
    if not ports or any(isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535 for port in ports):
        raise ValueError("Informe ao menos uma porta UDP válida para Wake-on-LAN.")
    packet = build_magic_packet(target.mac)

    sent = False
    last_error: OSError | None = None
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(1.0)
        sock.bind((target.source, 0))
        for port in dict.fromkeys(ports):
            try:
                sock.sendto(packet, (target.broadcast, port))
                sent = True
            except OSError as exc:
                last_error = exc
    if not sent and last_error is not None:
        raise last_error
    return target.mac
