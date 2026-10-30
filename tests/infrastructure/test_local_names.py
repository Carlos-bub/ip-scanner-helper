"""Reverse-name regressions with synthetic packets and transports; no network."""

from ipaddress import IPv4Address
import socket
import struct
from threading import Event
from unittest import TestCase
from unittest.mock import MagicMock, patch

from ip_scanner_helper.application.errors import ProbeTimeout, ScanCancelled
from ip_scanner_helper.application.timing import ProbeContext
from ip_scanner_helper.domain.names import LocalName
from ip_scanner_helper.infrastructure.network.mdns_llmnr import encode_dns_name, parse_dns_name_response
from ip_scanner_helper.infrastructure.network.resolver import NetworkResolver


def rr(owner, kind, data, *, ttl=120, rclass=1):
    return encode_dns_name(owner) + struct.pack("!HHIH", kind, rclass, ttl, len(data)) + data


def response(*records, txid=0x4D44, flags=0x8400, additional=()):
    return struct.pack("!HHHHHH", txid, flags, 0, len(records), 0, len(additional)) + b"".join(records + additional)


def ptr(ip="192.0.2.10", name="PC-LAB.local", **kwargs):
    return rr(IPv4Address(ip).reverse_pointer, 12, encode_dns_name(name), **kwargs)


class LocalNameTests(TestCase):
    def parse(self, packet):
        return parse_dns_name_response(packet, expected_ip="192.0.2.10", expected_id=0x4D44)

    def test_wrong_ip_ptr_is_rejected_even_when_it_arrives_from_target(self):
        packet = response(ptr("192.0.2.99", "OUTRO-PC.local"))
        self.assertIsNone(self.parse(packet))
        with patch.object(NetworkResolver, "_udp_exchange", return_value=packet):
            self.assertIsNone(NetworkResolver.query_mdns("192.0.2.10"))

    def test_additional_service_names_and_other_addresses_are_not_hostname_answers(self):
        packet = response(
            rr("_ipp._tcp.local", 12, encode_dns_name("Impressora._ipp._tcp.local")),
            additional=(rr("OUTRO-PC.local", 1, b"\xc0\x00\x02\x63"),
                        rr("Impressora._ipp._tcp.local", 33, b"\0" * 6 + encode_dns_name("print-server.local"))))
        self.assertIsNone(self.parse(packet))
        self.assertIsNone(self.parse(response(additional=(ptr(),))))

    def test_only_matching_ptr_is_used_among_multiple_records(self):
        self.assertEqual(self.parse(response(ptr("192.0.2.99"), ptr(name="CERTO.local"))), "CERTO.local")

    def test_wrong_transaction_expired_non_in_and_truncated_answers_are_rejected(self):
        packets = (response(ptr(), txid=0), response(ptr(), txid=4), response(ptr(ttl=0)),
                   response(ptr(rclass=3)), response(ptr(), flags=0x8600), response(ptr())[:-1],
                   response(ptr(), b"\xc0"), response(ptr(), additional=(b"\xc0",)))
        for packet in packets:
            with self.subTest(packet=packet):
                self.assertIsNone(self.parse(packet))

    def test_cache_flush_bit_is_allowed_but_rdata_cannot_cross_record_boundary(self):
        self.assertEqual(self.parse(response(ptr(rclass=0x8001))), "PC-LAB.local")
        owner = IPv4Address("192.0.2.10").reverse_pointer
        packet = response(rr(owner, 12, b"\x04") + b"TEST\0")
        self.assertIsNone(self.parse(packet))

    def test_mdns_does_not_invent_local_suffix(self):
        with patch.object(NetworkResolver, "_udp_exchange", return_value=response(ptr(name="PC-LAB"))):
            self.assertEqual(NetworkResolver.query_mdns("192.0.2.10"), "PC-LAB")

    def test_llmnr_uses_tcp_and_validates_the_requested_ip(self):
        with patch.object(NetworkResolver, "_tcp_dns_exchange", return_value=response(ptr(name="PC-LAB"), txid=0x4C4C)) as tcp, \
             patch.object(NetworkResolver, "_udp_exchange") as udp:
            self.assertEqual(NetworkResolver.query_llmnr("192.0.2.10"), "PC-LAB")
        self.assertEqual(tcp.call_args.args[:2], ("192.0.2.10", 5355))
        udp.assert_not_called()

    def test_tcp_length_prefix_and_fragmented_reads(self):
        packet = response(ptr(), txid=0x4C4C)
        wire = bytearray(struct.pack("!H", len(packet)) + packet)
        sock = MagicMock()

        def read(size):
            count = min(size, 3, len(wire))
            chunk = bytes(wire[:count])
            del wire[:count]
            return chunk

        sock.recv.side_effect = read
        events = []
        sock.setsockopt.side_effect = lambda *args: events.append("ttl")
        sock.connect.side_effect = lambda *args: events.append("connect")
        with patch("ip_scanner_helper.infrastructure.network.resolver.socket.socket") as create:
            create.return_value.__enter__.return_value = sock
            self.assertEqual(NetworkResolver._tcp_dns_exchange("192.0.2.10", 5355, b"query", .4), packet)
        sock.sendall.assert_called_once_with(b"\x00\x05query")
        self.assertEqual(events, ["ttl", "connect"])
        sock.setsockopt.assert_called_once_with(socket.IPPROTO_IP, socket.IP_TTL, 1)

    def test_tcp_closed_connection_does_not_loop(self):
        with patch("ip_scanner_helper.infrastructure.network.resolver.socket.socket") as create:
            create.return_value.__enter__.return_value.recv.return_value = b""
            with self.assertRaises(OSError):
                NetworkResolver._tcp_dns_exchange("192.0.2.10", 5355, b"query", .4)

    def test_llmnr_zero_cache_ttl_is_usable_but_mdns_goodbye_is_not(self):
        packet = response(ptr(name="PC-LAB", ttl=0), txid=0x4C4C, flags=0x8000)
        with patch.object(NetworkResolver, "_tcp_dns_exchange", return_value=packet):
            self.assertEqual(NetworkResolver.query_llmnr("192.0.2.10"), "PC-LAB")
        self.assertIsNone(self.parse(response(ptr(ttl=0))))

    def test_llmnr_still_runs_after_other_local_lookups_use_their_time(self):
        now = [0.0]
        context = ProbeContext.target(.4, Event(), clock=lambda: now[0])
        calls = []

        def silent_udp(ip, port, payload, timeout, *, context):
            calls.append(port)
            now[0] += timeout
            context.check()
            raise AssertionError("Expected the step's timeout")

        def tcp(ip, port, payload, timeout, *, context):
            calls.append(port)
            self.assertGreater(timeout, 0)
            return response(ptr(name="PC-LAB"), txid=0x4C4C)

        with patch.object(NetworkResolver, "_udp_exchange", side_effect=silent_udp), \
             patch.object(NetworkResolver, "_tcp_dns_exchange", side_effect=tcp):
            self.assertEqual(NetworkResolver.query_netbios("192.0.2.10", context=context), LocalName("PC-LAB", "LLMNR"))
        self.assertEqual(calls, [137, 5353, 5355])
        self.assertLess(now[0], .4)

    def test_cancellation_does_not_start_another_fallback(self):
        cancelled = Event()
        context = ProbeContext.target(.4, cancelled)

        def cancel(*args, **kwargs):
            cancelled.set()
            raise ProbeTimeout()

        with patch.object(NetworkResolver, "_udp_exchange", side_effect=cancel), \
             patch.object(NetworkResolver, "_tcp_dns_exchange") as tcp:
            with self.assertRaises(ScanCancelled):
                NetworkResolver.query_netbios("192.0.2.10", context=context)
        tcp.assert_not_called()
