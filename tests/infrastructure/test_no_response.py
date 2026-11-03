"""Network silence is distinct from queries that could not be completed."""

from threading import Event
import subprocess
import unittest
from unittest.mock import patch

from ip_scanner_helper.application.errors import ProbeTimeout, ScanCancelled, TargetBudgetExceeded
from ip_scanner_helper.application.scanner import ScanOptions, scan_device
from ip_scanner_helper.application.timing import ProbeContext
from ip_scanner_helper.infrastructure.network.resolver import NetworkResolver
from tests.application.test_timing import Clock, fixture_probe


class NoResponseTests(unittest.TestCase):
    def test_last_silent_snmp_attempt_finishes_without_false_truncation(self):
        clock = Clock()
        context = ProbeContext.target(10, Event(), clock=clock)

        def silent(ip, oid, community, version, timeout, *, context):
            clock.advance(timeout + .015)
            raise TimeoutError()

        with patch("ip_scanner_helper.infrastructure.network.resolver.query", side_effect=silent) as query:
            self.assertEqual(NetworkResolver.query_snmp("192.0.2.1", context=context), (None, None, None))
        self.assertEqual(query.call_count, 4)
        self.assertGreater(clock.now, 4 * .35 + .05)

    def test_snmp_queries_not_attempted_still_mean_incomplete(self):
        clock = Clock()
        context = ProbeContext.target(10, Event(), clock=clock)

        def silent(*args, context, **kwargs):
            clock.advance(context.remaining() + .01)
            raise TimeoutError()

        with patch("ip_scanner_helper.infrastructure.network.resolver.query", side_effect=silent) as query:
            with self.assertRaises(ProbeTimeout) as error:
                NetworkResolver.query_snmp("192.0.2.1", context=context)
        self.assertNotIsInstance(error.exception, TargetBudgetExceeded)
        self.assertEqual(query.call_count, 1)

    def test_snmp_target_deadline_is_not_silenced(self):
        for target in (.1, 1.455):
            with self.subTest(target=target):
                clock = Clock()
                context = ProbeContext.target(target, Event(), clock=clock)

                def silent(ip, oid, community, version, timeout, *, context):
                    clock.advance(timeout + .015)
                    raise TimeoutError()

                with patch("ip_scanner_helper.infrastructure.network.resolver.query", side_effect=silent):
                    with self.assertRaises(TargetBudgetExceeded):
                        NetworkResolver.query_snmp("192.0.2.1", context=context)

    def test_last_snmp_reply_timeout_preserves_a_name_from_the_previous_request(self):
        clock = Clock()
        context = ProbeContext.target(10, Event(), clock=clock)

        def reply(ip, oid, community, version, timeout, *, context):
            if version == 0 and oid.endswith(".5.0"):
                return [(oid, 4, b"sw-lab")]
            clock.advance(context.remaining() + .01 if version == 0 else timeout)
            raise TimeoutError()

        with patch("ip_scanner_helper.infrastructure.network.resolver.query", side_effect=reply):
            self.assertEqual(NetworkResolver.query_snmp("192.0.2.1", context=context), ("sw-lab", None, "SNMP v1"))

    def test_dns_cli_reply_timeout_is_empty_but_target_and_cancel_still_propagate(self):
        for situation in ("reply", "target", "cancel"):
            with self.subTest(situation=situation):
                clock, cancelled = Clock(), Event()
                context = ProbeContext.target(.1 if situation == "target" else 10, cancelled, clock=clock)

                def silent(*args, **kwargs):
                    clock.advance(kwargs["timeout"] + .01)
                    if situation == "cancel":
                        cancelled.set()
                    raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

                with patch("ip_scanner_helper.infrastructure.network.resolver.subprocess.run", side_effect=silent):
                    if situation == "reply":
                        self.assertIsNone(NetworkResolver.query_dns_ptr_cli("192.0.2.1", context=context))
                    else:
                        with self.assertRaises(ScanCancelled if situation == "cancel" else TargetBudgetExceeded):
                            NetworkResolver.query_dns_ptr_cli("192.0.2.1", context=context)

    def test_silent_local_name_fallbacks_are_all_attempted_without_false_truncation(self):
        clock = Clock()
        context = ProbeContext.target(10, Event(), clock=clock)
        ports = []

        def silent(ip, port, payload, timeout, *, context):
            ports.append(port)
            clock.advance(timeout + .001)
            raise TimeoutError()

        with patch.object(NetworkResolver, "_udp_exchange", side_effect=silent), \
             patch.object(NetworkResolver, "_tcp_dns_exchange", side_effect=silent):
            self.assertIsNone(NetworkResolver.query_netbios("192.0.2.1", context=context))
        self.assertEqual(ports, [137, 5353, 5355])

    def test_local_name_timeout_does_not_hide_target_exhaustion_or_cancellation(self):
        for situation in ("target", "cancel"):
            with self.subTest(situation=situation):
                clock, cancelled = Clock(), Event()
                context = ProbeContext.target(.1, cancelled, clock=clock)

                def silent(*args, **kwargs):
                    clock.advance(.2)
                    if situation == "cancel":
                        cancelled.set()
                    raise TimeoutError()

                with patch.object(NetworkResolver, "_tcp_dns_exchange", side_effect=silent):
                    with self.assertRaises(ScanCancelled if situation == "cancel" else TargetBudgetExceeded):
                        NetworkResolver.query_llmnr("192.0.2.1", context=context)

    def test_unresponsive_address_is_omitted_without_claiming_it_is_free(self):
        clock = Clock()
        resolver, _ = fixture_probe()
        resolver.query_snmp = NetworkResolver.query_snmp
        observations = []

        def silent(ip, oid, community, version, timeout, *, context):
            clock.advance(timeout + .015)
            raise TimeoutError()

        with patch("ip_scanner_helper.infrastructure.network.resolver.query", side_effect=silent):
            result = scan_device("192.0.2.1", ScanOptions(mode="Rápido"), Event(), {},
                                 resolver=resolver, observer=observations.append, clock=clock)
        self.assertIsNone(result)
        self.assertEqual(next(item.outcome for item in observations if item.probe == "snmp"), "no_result")

    def test_confirmed_presence_without_local_name_is_not_incomplete(self):
        clock = Clock()
        resolver, _ = fixture_probe(ping_measurement=(True, 1))
        resolver.query_netbios = NetworkResolver.query_netbios
        observations = []

        def silent(ip, port, payload, timeout, *, context):
            clock.advance(timeout + .001)
            raise TimeoutError()

        with patch.object(NetworkResolver, "_udp_exchange", side_effect=silent), \
             patch.object(NetworkResolver, "_tcp_dns_exchange", side_effect=silent):
            result = scan_device("192.0.2.1", ScanOptions(mode="Rápido"), Event(), {},
                                 resolver=resolver, observer=observations.append, clock=clock)
        self.assertTrue(result["coleta_completa"])
        self.assertEqual(result["status"], "Confirmado nesta varredura")
        self.assertEqual(next(item.outcome for item in observations if item.probe == "netbios"), "no_result")
