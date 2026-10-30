from threading import Event, Lock
import time
import unittest

from ip_scanner_helper.application.windows_inventory import query_users


class WindowsInventoryTests(unittest.TestCase):
    def test_at_most_two_requests_run_and_results_preserve_target_mapping(self):
        class Client:
            active, peak = 0, 0
            lock = Lock()
            def request(self, request, cancelled):
                with self.lock:
                    self.active += 1
                    self.peak = max(self.peak, self.active)
                time.sleep(.01)
                with self.lock:
                    self.active -= 1
                return {"users": [{"username": request["ip"]}]}
        client = Client()
        targets = [f"192.0.2.{i}" for i in range(1, 7)]
        result = query_users(client, targets, Event())
        self.assertEqual(set(result["results"]), set(targets))
        self.assertLessEqual(client.peak, 2)
        self.assertFalse(result["limited"])

    def test_deadline_stops_admitting_targets_and_cancels_active_helpers(self):
        class Client:
            def request(self, request, cancelled):
                cancelled.wait(2)
                raise OSError("Cancelado")
        result = query_users(Client(), [f"192.0.2.{i}" for i in range(1, 100)], Event(), budget=.01)
        self.assertTrue(result["limited"])
        self.assertLessEqual(result["submitted"], 2)
        self.assertEqual(result["results"], {})
