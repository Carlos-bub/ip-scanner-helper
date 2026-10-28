from datetime import datetime, timedelta, timezone
import unittest

from ip_scanner_helper.domain.history_maintenance import expired_session, observation_age
from ip_scanner_helper.domain.preferences import Preferences
from tests.history_fixtures import snapshot


class HistoryMaintenanceTests(unittest.TestCase):
    def test_preferences_presets_are_strict_and_roundtrip(self):
        for days in (0, 30, 60, 90, 180, 365):
            value = Preferences(history_retention_days=days)
            self.assertEqual(Preferences.from_dict(value.to_dict()), value)
        for key in ("history_retention_days", "observation_aging_days"):
            for invalid in (True, False, None, 15.0, "90", -1, 5, 400):
                with self.subTest(key=key, invalid=invalid), self.assertRaises(ValueError):
                    Preferences.from_dict({key: invalid})

    def test_expiry_uses_aware_completion_and_protects_running_and_boundary(self):
        now = datetime(2026, 10, 28, 12, tzinfo=timezone.utc)
        cutoff = now - timedelta(days=90)
        old = snapshot(started_at=(cutoff - timedelta(hours=1)).isoformat(), finished_at=(cutoff - timedelta(seconds=1)).isoformat())
        self.assertTrue(expired_session(old, 90, now.isoformat()))
        self.assertFalse(expired_session(old, 0, now.isoformat()))
        old["finished_at"] = cutoff.astimezone(timezone(timedelta(hours=-3))).isoformat()
        self.assertFalse(expired_session(old, 90, now.isoformat()))
        old.update(status="running", finished_at=None)
        self.assertFalse(expired_session(old, 90, now.isoformat()))

    def test_age_is_information_not_address_state_and_unknown_is_not_recent(self):
        value = observation_age("2026-10-01T12:00:00+00:00", "2026-10-16T12:00:00+00:00", 15)
        self.assertTrue(value["aged"])
        self.assertEqual(value["age_days"], 15)
        self.assertNotIn("state", value)
        self.assertFalse(observation_age(None, "2026-10-28T12:00:00+00:00", 15)["aged"])
        self.assertFalse(observation_age("2026-10-29T12:00:00+00:00", "2026-10-28T12:00:00+00:00", 15)["aged"])
