import ctypes
import struct
import socket
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from ip_scanner_helper.infrastructure.network.resolver import NetworkResolver
from ip_scanner_helper.infrastructure.network.windows_network import (
    EchoReplyHeader,
    IpNetRow,
    get_ipv4_arp_table,
    ping_ipv4,
)


class NativeIcmpTests(unittest.TestCase):
    def api(self, rtt=7, status=0, count=1, address="192.0.2.1", ttl=128):
        def send(handle, destination, payload, size, options, reply, capacity, timeout):
            header = EchoReplyHeader.from_buffer(reply)
            header.address = struct.unpack("<I", socket.inet_aton(address))[0]
            header.status, header.round_trip_ms, header.ttl = status, rtt, ttl
            return count
        return SimpleNamespace(IcmpCreateFile=Mock(return_value=0x12345678ABCDEF),
                               IcmpSendEcho=Mock(side_effect=send), IcmpCloseHandle=Mock())

    def test_native_rtt_and_submillisecond_value_use_reply_not_wall_clock(self):
        for rtt, expected in ((7, 7.0), (0, "< 1 ms")):
            api = self.api(rtt=rtt, ttl=128)
            with patch("ip_scanner_helper.infrastructure.network.windows_network._icmp_api", return_value=api):
                self.assertEqual(ping_ipv4("192.0.2.1"), (True, expected))
                self.assertEqual(ping_ipv4("192.0.2.1", include_ttl=True), (True, expected, 128))
            self.assertEqual(api.IcmpSendEcho.call_args.args[0], 0x12345678ABCDEF)
            self.assertEqual(api.IcmpSendEcho.call_args.args[-1], 500)
            self.assertEqual(api.IcmpCloseHandle.call_count, 2)

    def test_timeout_unreachable_and_different_reply_source_do_not_prove_presence(self):
        for kwargs in ({"count": 0}, {"status": 11003}, {"address": "192.0.2.254"}):
            api = self.api(**kwargs)
            with patch("ip_scanner_helper.infrastructure.network.windows_network._icmp_api", return_value=api):
                self.assertEqual(ping_ipv4("192.0.2.1"), (False, None))
            api.IcmpCloseHandle.assert_called_once()

    def test_invalid_handle_and_exception_do_not_leak(self):
        api = self.api()
        api.IcmpCreateFile.return_value = ctypes.c_void_p(-1).value
        with patch("ip_scanner_helper.infrastructure.network.windows_network._icmp_api", return_value=api), self.assertRaises(OSError):
            ping_ipv4("192.0.2.1")
        api.IcmpCloseHandle.assert_not_called()
        api = self.api()
        api.IcmpSendEcho.side_effect = OSError("Native failure")
        with patch("ip_scanner_helper.infrastructure.network.windows_network._icmp_api", return_value=api), self.assertRaises(OSError):
            ping_ipv4("192.0.2.1")
        api.IcmpCloseHandle.assert_called_once()

    def test_cli_fallback_only_when_native_api_unavailable(self):
        with patch("ip_scanner_helper.infrastructure.network.resolver.os.name", "nt"), \
             patch("ip_scanner_helper.infrastructure.network.resolver.ping_ipv4", return_value=(False, None)) as native, \
             patch.object(NetworkResolver, "ping_measurement_cli", return_value=(True, 8)) as cli:
            self.assertEqual(NetworkResolver.ping_measurement("192.0.2.1"), (False, None))
            cli.assert_not_called()
            native.side_effect = OSError("Unavailable")
            self.assertEqual(NetworkResolver.ping_measurement("192.0.2.1"), (True, 8))
            cli.assert_called_once()


class NativeArpTableTests(unittest.TestCase):
    @staticmethod
    def _row(ip, mac_text, kind=3, phys_len=6):
        row = IpNetRow()
        row.index = 1
        row.phys_len = phys_len
        mac_bytes = [int(part, 16) for part in mac_text.split(":")]
        for idx, value in enumerate(mac_bytes[:8]):
            row.phys[idx] = value
        row.addr = struct.unpack("<I", socket.inet_aton(ip))[0]
        row.kind = kind
        return row

    def test_reads_valid_unicast_entries_and_filters_invalid_or_group_rows(self):
        rows = [
            self._row("192.0.2.10", "02:00:00:00:00:0a", kind=3),
            self._row("192.0.2.11", "02:00:00:00:00:0b", kind=4),
            self._row("192.0.2.11", "02:00:00:00:00:bb", kind=3),  # dynamic wins over static
            self._row("192.0.2.12", "02:00:00:00:00:0c", kind=2),  # MIB_IPNET_TYPE_INVALID
            self._row("192.0.2.13", "00:00:00:00:00:00", kind=3),  # all-zero MAC
            self._row("192.0.2.255", "ff:ff:ff:ff:ff:ff", kind=4),  # broadcast MAC
            self._row("224.0.0.22", "01:00:5e:00:00:16", kind=4),  # multicast MAC/IP
            self._row("127.0.0.1", "02:00:00:00:00:7f", kind=3),   # loopback IP
            self._row("192.0.2.14", "02:00:00:00:00:0e", kind=3, phys_len=4),
        ]

        def fill(buffer, size_ptr, order):
            ctypes.c_uint32.from_buffer(buffer).value = len(rows)
            target = (IpNetRow * len(rows)).from_buffer(buffer, ctypes.sizeof(ctypes.c_uint32))
            for idx, item in enumerate(rows):
                target[idx] = item
            return 0

        api = SimpleNamespace(GetIpNetTable=Mock(side_effect=fill))
        with patch("ip_scanner_helper.infrastructure.network.windows_network._arp_table_api", return_value=api):
            self.assertEqual(
                get_ipv4_arp_table(),
                {
                    "192.0.2.10": "02:00:00:00:00:0A",
                    "192.0.2.11": "02:00:00:00:00:BB",
                },
            )

    def test_buffer_overflow_retries_and_empty_table_returns_empty_dict(self):
        row = self._row("192.0.2.25", "02:00:00:00:00:25", kind=3)
        calls = []

        def fill(buffer, size_ptr, order):
            calls.append(len(buffer))
            if len(calls) == 1:
                ctypes.cast(size_ptr, ctypes.POINTER(ctypes.c_uint32)).contents.value = 32768
                return 122  # ERROR_INSUFFICIENT_BUFFER
            ctypes.c_uint32.from_buffer(buffer).value = 1
            (IpNetRow * 1).from_buffer(buffer, ctypes.sizeof(ctypes.c_uint32))[0] = row
            return 0

        api = SimpleNamespace(GetIpNetTable=Mock(side_effect=fill))
        with patch("ip_scanner_helper.infrastructure.network.windows_network._arp_table_api", return_value=api):
            self.assertEqual(get_ipv4_arp_table(), {"192.0.2.25": "02:00:00:00:00:25"})
        self.assertEqual(calls, [16384, 32768])

        for empty_status in (232, 1168):
            api = SimpleNamespace(GetIpNetTable=Mock(return_value=empty_status))
            with patch("ip_scanner_helper.infrastructure.network.windows_network._arp_table_api", return_value=api):
                self.assertEqual(get_ipv4_arp_table(), {})

    def test_corrupted_count_or_api_error_raises_oserror(self):
        def corrupted(buffer, size_ptr, order):
            ctypes.c_uint32.from_buffer(buffer).value = 99999
            return 0

        for side_effect in (corrupted, Mock(return_value=50)):
            api = SimpleNamespace(GetIpNetTable=Mock(side_effect=side_effect))
            with patch("ip_scanner_helper.infrastructure.network.windows_network._arp_table_api", return_value=api), \
                 self.assertRaises(OSError):
                get_ipv4_arp_table()

    def test_resolver_uses_native_arp_table_and_falls_back_to_cli_only_on_oserror(self):
        with patch("ip_scanner_helper.infrastructure.network.resolver.os.name", "nt"), \
             patch("ip_scanner_helper.infrastructure.network.resolver.get_ipv4_arp_table",
                   return_value={"192.0.2.1": "02:00:00:00:00:01"}) as native, \
             patch.object(NetworkResolver, "carregar_arp_cache_cli",
                          return_value={"192.0.2.2": "02:00:00:00:00:02"}) as cli:
            self.assertEqual(NetworkResolver.carregar_arp_cache(), {"192.0.2.1": "02:00:00:00:00:01"})
            cli.assert_not_called()
            native.side_effect = OSError("GetIpNetTable unavailable")
            self.assertEqual(NetworkResolver.carregar_arp_cache(), {"192.0.2.2": "02:00:00:00:00:02"})
            cli.assert_called_once()


if __name__ == "__main__":
    unittest.main()
