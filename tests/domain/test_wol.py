"""Wake-on-LAN targets use the selected subnet rather than a guessed /24."""

import unittest

from ip_scanner_helper.domain.interfaces import LocalInterface
from ip_scanner_helper.domain.wol import build_magic_packet, prepare_wake_target


class WakeTargetTests(unittest.TestCase):
    def test_real_prefix_and_source_are_preserved(self):
        for source, prefix, ip, broadcast in (
            ("10.12.4.7", 16, "10.12.9.10", "10.12.255.255"),
            ("192.0.2.10", 23, "192.0.3.22", "192.0.3.255"),
            ("192.0.2.130", 25, "192.0.2.160", "192.0.2.255"),
            ("192.0.2.10", 25, "192.0.2.22", "192.0.2.127"),
            ("192.0.2.1", 30, "192.0.2.2", "192.0.2.3"),
        ):
            with self.subTest(source=source, prefix=prefix):
                target = prepare_wake_target("02-11-22-33-44-55", ip, LocalInterface("Lab", source, prefix, None))
                self.assertEqual((target.mac, target.source, target.broadcast), ("02:11:22:33:44:55", source, broadcast))

    def test_off_subnet_and_non_host_addresses_are_rejected(self):
        interface = LocalInterface("Lab", "192.0.2.10", 25, None)
        for ip in ("192.0.2.160", "192.0.3.1", "192.0.2.0", "192.0.2.127", "192.0.2.10",
                   "0.0.0.0", "127.0.0.1", "224.0.0.1", "255.255.255.255", "::1", "invalid"):
            with self.subTest(ip=ip), self.assertRaises(ValueError):
                prepare_wake_target("00:11:22:33:44:55", ip, interface)

    def test_missing_or_non_broadcast_interface_is_rejected(self):
        for prefix in (0, 31, 32, True, "24", -1, 33):
            with self.subTest(prefix=prefix), self.assertRaises(ValueError):
                prepare_wake_target("00:11:22:33:44:55", "192.0.2.20", LocalInterface("Lab", "192.0.2.10", prefix, None))
        with self.assertRaises(ValueError):
            prepare_wake_target("00:11:22:33:44:55", "192.0.2.20", None)

    def test_magic_packet_rejects_invalid_mac_but_accepts_local_unicast(self):
        self.assertEqual(build_magic_packet("02:11:22:33:44:55"), b"\xff" * 6 + bytes.fromhex("021122334455") * 16)
        for mac in (None, "", "not a mac", "00:00:00:00:00:00", "FF:FF:FF:FF:FF:FF", "01:00:5E:00:00:01"):
            with self.subTest(mac=mac), self.assertRaises(ValueError):
                build_magic_packet(mac)
