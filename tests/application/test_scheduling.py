import unittest

from ip_scanner_helper.application.scheduling import RecurringSchedule


class SchedulingTests(unittest.TestCase):
    def setUp(self):
        self.now, self.wall = 0.0, 100000.0
        self.policy = RecurringSchedule(monotonic=lambda: self.now, wall_clock=lambda: self.wall)

    def advance(self, seconds, *, busy=False):
        result = None
        for _ in range(seconds):
            self.now += 1
            self.wall += 1
            result = self.policy.tick(busy=busy)
        return result

    def test_disabled_until_explicit_activation(self):
        self.advance(2000)
        self.assertFalse(self.policy.active)
        self.assertIsNone(self.policy.deadline)
        with self.assertRaises(ValueError):
            self.policy.arm(0)

    def test_claim_once_and_fixed_delay_from_matching_completion(self):
        self.policy.arm(15)
        self.assertIsNone(self.advance(899))
        self.assertEqual(self.advance(1), "due")
        self.assertIsNone(self.advance(10))
        self.policy.started("session")
        self.advance(1000)
        self.assertFalse(self.policy.finished("old-session"))
        self.assertEqual(self.policy.phase, "running")
        self.assertTrue(self.policy.finished("session"))
        self.assertEqual(self.policy.remaining, 900)
        self.assertEqual(self.advance(900), "due")

    def test_busy_slot_waits_full_interval_without_backlog(self):
        self.policy.arm(15)
        self.assertEqual(self.advance(900, busy=True), "busy")
        self.assertEqual(self.policy.remaining, 900)
        self.assertIsNone(self.advance(899))
        self.assertEqual(self.advance(1), "due")

    def test_suspend_rebases_even_if_monotonic_stopped_during_sleep(self):
        for mono_jump, wall_jump in ((3600, 3600), (1, 3600), (1, -3600), (-30, 1)):
            with self.subTest(mono_jump=mono_jump, wall_jump=wall_jump):
                self.policy.arm(15)
                self.advance(899)
                self.now += mono_jump
                self.wall += wall_jump
                self.assertEqual(self.policy.tick(), "rebase")
                self.assertEqual(self.policy.remaining, 900)
                self.assertEqual(self.advance(900), "due")

    def test_resume_while_checking_invalidates_claim_and_running_waits_for_finish(self):
        self.policy.arm(15)
        self.advance(900)
        self.now += 1000
        self.wall += 1000
        self.assertEqual(self.policy.tick(), "rebase")
        self.assertEqual(self.advance(900), "due")
        self.policy.started("active")
        self.now += 3600
        self.wall += 3600
        self.assertIsNone(self.policy.tick())
        self.assertEqual(self.policy.phase, "running")
        self.policy.finished("active")
        self.assertEqual(self.policy.remaining, 900)

    def test_pause_discards_deadline_and_late_completions(self):
        self.policy.arm(15)
        self.advance(900)
        self.policy.started("active")
        self.policy.stop(paused=True)
        self.assertFalse(self.policy.finished("active"))
        self.assertFalse(self.policy.active)
        self.assertEqual(self.policy.phase, "paused")
        self.advance(2000)
        self.policy.arm(30)
        self.assertEqual(self.policy.remaining, 1800)
        self.policy.stop()
        self.assertEqual(self.policy.phase, "off")
