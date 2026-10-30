"""UDP sends are simulated: no packet leaves the test suite."""

import socket
import unittest
from unittest.mock import call, patch

from ip_scanner_helper.domain.interfaces import LocalInterface
from ip_scanner_helper.domain.wol import build_magic_packet
from ip_scanner_helper.infrastructure.network.wol import send_wake_on_lan


class WakeSenderTests(unittest.TestCase):
    def setUp(self):
        self.interface = LocalInterface("Lab", "192.0.2.10", 25, None)
        self.mac = "00:11:22:33:44:55"
        patcher = patch("ip_scanner_helper.infrastructure.network.wol.socket.socket")
        self.factory = patcher.start()
        self.addCleanup(patcher.stop)
        self.sock = self.factory.return_value.__enter__.return_value

    def test_binds_source_before_sending_only_to_directed_broadcast(self):
        self.assertEqual(send_wake_on_lan(self.mac, "192.0.2.22", self.interface), self.mac)
        packet = build_magic_packet(self.mac)
        self.assertEqual(self.sock.method_calls, [
            call.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1),
            call.settimeout(1.0), call.bind(("192.0.2.10", 0)),
            call.sendto(packet, ("192.0.2.127", 9)), call.sendto(packet, ("192.0.2.127", 7)),
        ])

    def test_invalid_targets_and_ports_never_open_socket(self):
        for ports in ((), (0,), (65536,), (True,), ("9",)):
            with self.subTest(ports=ports), self.assertRaises(ValueError):
                send_wake_on_lan(self.mac, "192.0.2.22", self.interface, ports=ports)
        with self.assertRaises(ValueError):
            send_wake_on_lan(self.mac, "192.0.3.22", self.interface)
        self.factory.assert_not_called()

    def test_unavailable_source_does_not_fall_back_to_another_interface(self):
        self.sock.bind.side_effect = OSError("Source unavailable")
        with self.assertRaisesRegex(OSError, "Source unavailable"):
            send_wake_on_lan(self.mac, "192.0.2.22", self.interface)
        self.sock.sendto.assert_not_called()

    def test_all_failed_ports_raise_and_close_socket(self):
        self.sock.sendto.side_effect = OSError("Broadcast blocked")
        with self.assertRaisesRegex(OSError, "Broadcast blocked"):
            send_wake_on_lan(self.mac, "192.0.2.22", self.interface)
        self.assertEqual(self.sock.sendto.call_count, 2)
        self.factory.return_value.__exit__.assert_called_once()

    def test_one_accepted_port_is_enough_and_duplicate_ports_are_not_resent(self):
        self.sock.sendto.side_effect = [OSError("Port blocked"), 102]
        self.assertEqual(send_wake_on_lan(self.mac, "192.0.2.22", self.interface, ports=(9, 7, 7)), self.mac)
        self.assertEqual(self.sock.sendto.call_count, 2)
