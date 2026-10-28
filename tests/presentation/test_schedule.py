from dataclasses import replace
from queue import Queue
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from PySide6.QtCore import QCoreApplication

from ip_scanner_helper.application.scan_service import ScanEvent
from ip_scanner_helper.application.scheduling import RecurringSchedule
from ip_scanner_helper.domain.credentials import CredentialError, SnmpCredential
from ip_scanner_helper.domain.interfaces import LocalInterface
from ip_scanner_helper.domain.preferences import Preferences
from ip_scanner_helper.presentation.qt_controller import ScannerController


class ScheduleControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.service = SimpleNamespace(events=Queue(), start=Mock(return_value="scheduled-1"), cancel=Mock(), running=False)
        self.interface = LocalInterface("Ethernet", "192.0.2.100", 24, "192.0.2.1", "fixture-adapter")
        self.desktop = SimpleNamespace(discover_interfaces=Mock(return_value=[self.interface]))
        self.store = SimpleNamespace(save=Mock())
        self.controller = ScannerController(self.service, self.desktop, auto_discover=False,
                                            preferences=Preferences(schedule_interval_minutes=15), preferences_store=self.store)
        self.addCleanup(self.controller.close)
        c = self.controller
        c._interfaces = [self.interface]
        c.selectInterface(0)
        c.setTarget("192.0.2.1-192.0.2.3")
        c.setEnvironmentName("Laboratório")
        self.agenda = c.scheduler
        self.agenda.timer.stop()
        self.now, self.wall = 0.0, 100000.0
        self.agenda.policy = RecurringSchedule(monotonic=lambda: self.now, wall_clock=lambda: self.wall)
        self.pending = []
        c._async = lambda key, operation, callback: self.pending.append((operation, callback))

    def advance(self, seconds):
        for _ in range(seconds):
            self.now += 1
            self.wall += 1
            self.agenda.poll()

    def verify(self, *, result=None, error=None):
        operation, callback = self.pending.pop(0)
        callback(operation() if result is None else result, error)

    def activate_due(self):
        self.assertTrue(self.agenda.activate("synthetic-secret"))
        self.advance(900)
        self.assertEqual(self.agenda.policy.phase, "checking")

    def finish(self, session="scheduled-1", cancelled=False):
        self.service.events.put(ScanEvent(session, "finished", {"completed": 3, "total": 3, "errors": 0, "cancelled": cancelled}))
        self.controller.poll()

    def test_no_automatic_or_immediate_scan_and_context_captured(self):
        self.advance(1800)
        self.service.start.assert_not_called()
        self.activate_due()
        self.service.start.assert_not_called()
        self.verify()
        targets, options = self.service.start.call_args.args
        self.assertEqual(tuple(targets), ("192.0.2.1", "192.0.2.2", "192.0.2.3"))
        self.assertEqual(options.community, "synthetic-secret")
        self.assertEqual(options.network_context.environment_label, "Laboratório")
        self.assertEqual(self.controller.state["scanTrigger"], "scheduled")
        self.assertEqual(self.agenda.policy.phase, "running")
        self.advance(1800)
        self.assertEqual(self.service.start.call_count, 1)
        self.finish("stale")
        self.assertEqual(self.agenda.policy.phase, "running")
        self.finish()
        self.assertEqual(self.agenda.policy.remaining, 900)
        self.assertNotIn("synthetic-secret", repr(self.agenda._plan))
        self.assertNotIn("synthetic-secret", str(self.agenda.state))
        self.assertNotIn("synthetic-secret", str(self.controller.preferencesDraft()))

    def test_requires_interval_selected_interface_and_named_environment(self):
        self.controller.setEnvironmentName("")
        self.assertFalse(self.agenda.activate("x"))
        self.controller.setEnvironmentName("Lab")
        self.controller._data["interfaceIndex"] = -1
        self.assertFalse(self.agenda.activate("x"))
        self.controller._data["interfaceIndex"] = 0
        self.controller.applyPreferences({"schedule_interval_minutes": 0})
        self.assertFalse(self.agenda.activate("x"))
        self.service.start.assert_not_called()

    def test_network_disappeared_changed_or_failed_pauses_without_scan(self):
        for result, error in (([], None), ([replace(self.interface, gateway="192.0.2.254")], None), ([], "failure")):
            with self.subTest(result=result, error=error):
                self.activate_due()
                self.verify(result=result, error=error)
                self.assertEqual(self.agenda.policy.phase, "paused")
                self.assertIsNone(self.agenda._plan)
        self.service.start.assert_not_called()

    def test_busy_before_or_after_interface_check_defers_without_queue(self):
        self.assertTrue(self.agenda.activate("x"))
        for field in ("switchBusy", "l2Busy", "interfacesBusy", "scanning"):
            self.controller._data[field] = True
            self.advance(900)
            self.assertEqual(len(self.pending), 0)
            self.assertEqual(self.agenda.policy.remaining, 900)
            self.controller._data[field] = False
        self.service.running = True
        self.advance(900)
        self.assertFalse(self.pending)
        self.service.running = False
        self.advance(900)
        self.controller._data["switchBusy"] = True
        self.verify()
        self.assertEqual(self.agenda.policy.remaining, 900)
        self.service.start.assert_not_called()

    def test_manual_start_invalidates_inflight_check_and_stop_pauses_schedule(self):
        self.activate_due()
        self.controller.startScan("manual", 2, 10)
        self.verify()
        self.assertEqual(self.service.start.call_count, 1)
        self.assertEqual(self.service.start.call_args.args[1].community, "manual")
        self.assertEqual(self.agenda.policy.phase, "paused")
        self.finish()
        self.activate_due()
        self.verify()
        self.controller.stopScan()
        self.service.cancel.assert_called()
        self.assertEqual(self.agenda.policy.phase, "paused")
        self.finish(cancelled=True)
        self.advance(1800)
        self.assertEqual(self.service.start.call_count, 2)

    def test_pause_does_not_cancel_running_scan_and_reactivation_uses_new_plan(self):
        self.activate_due()
        self.verify()
        self.agenda.pause()
        self.service.cancel.assert_not_called()
        self.assertTrue(self.controller.state["scanning"])
        self.assertFalse(self.agenda.activate("new"))
        self.finish()
        self.controller.setTarget("192.0.2.20")
        self.assertTrue(self.agenda.activate("new"))
        self.advance(900)
        self.verify()
        self.assertEqual(tuple(self.service.start.call_args.args[0]), ("192.0.2.20",))

    def test_configuration_changes_pause_but_theme_and_failed_saves_do_not(self):
        self.assertTrue(self.agenda.activate("x"))
        self.assertTrue(self.controller.applyPreferences({"theme": "dark"}))
        self.assertTrue(self.agenda.policy.active)
        self.store.save.side_effect = OSError("fixture")
        self.assertFalse(self.controller.applyPreferences({"workers": 4}))
        self.assertTrue(self.agenda.policy.active)
        self.store.save.side_effect = None
        self.assertTrue(self.controller.applyPreferences({"workers": 4}))
        self.assertEqual(self.agenda.policy.phase, "paused")
        for change in (lambda: self.controller.setTarget("192.0.2.20"), lambda: self.controller.setEnvironmentName("Outro"),
                       lambda: self.controller.setScanDefaults("Rápido", 3, 10),
                       lambda: self.controller.applyPreferences({"schedule_interval_minutes": 30})):
            self.assertTrue(self.agenda.activate("x"))
            change()
            self.assertEqual(self.agenda.policy.phase, "paused")

    def test_resume_and_close_discard_late_interface_callbacks(self):
        self.activate_due()
        self.now += 3600
        self.wall += 3600
        self.agenda.poll()
        self.verify()
        self.service.start.assert_not_called()
        self.assertEqual(self.agenda.policy.remaining, 900)
        self.advance(900)
        self.controller.close()
        self.verify()
        self.service.start.assert_not_called()
        self.assertIsNone(self.agenda._plan)
        self.assertFalse(self.agenda.timer.isActive())

    def test_vault_is_resolved_again_and_failure_never_falls_back_to_manual(self):
        c = self.controller
        identifier = "a" * 32
        c._vault = SimpleNamespace(resolve=Mock(return_value=SnmpCredential(identifier, "Lab", "old-secret", "Laboratório")))
        c._data["credentialId"] = identifier
        self.activate_due()
        c._vault.resolve.return_value = SnmpCredential(identifier, "Lab", "new-secret", "Laboratório")
        self.verify()
        self.assertEqual(self.service.start.call_args.args[1].community, "new-secret")
        self.finish()
        self.advance(900)
        c._vault.resolve.side_effect = CredentialError("unavailable")
        self.verify()
        self.assertEqual(self.service.start.call_count, 1)
        self.assertEqual(self.agenda.policy.phase, "paused")

    def test_demo_never_arms(self):
        self.controller.demo = True
        self.assertFalse(self.agenda.activate("x"))
        self.advance(1800)
        self.assertFalse(self.pending)

    def test_interface_check_timeout_and_resume_before_timer_discard_callbacks(self):
        self.activate_due()
        self.advance(16)
        self.assertEqual(self.agenda.policy.phase, "paused")
        self.verify()
        self.service.start.assert_not_called()
        self.activate_due()
        self.now += 3600
        self.wall += 3600
        self.verify()  # Completion arrives before the periodic timer.
        self.assertEqual(self.agenda.policy.phase, "armed")
        self.assertEqual(self.agenda.policy.remaining, 900)
        self.service.start.assert_not_called()
