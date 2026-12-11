"""
Automatic checks for src/kpis.py (roadmap step 9)

Fresh database -> agent drafts all 30 replies -> a few staff decisions ->
check that every KPI number is what we expect.

Run from the project folder (with .venv active):
    python -m unittest discover tests -v
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import agent       # noqa: E402
import approval    # noqa: E402
import database    # noqa: E402
import kpis        # noqa: E402
import mock_brain  # noqa: E402


class KpiTests(unittest.TestCase):

    def setUp(self):
        self.temp_folder = tempfile.TemporaryDirectory()
        self.conn = database.build_database(Path(self.temp_folder.name) / "test.db")
        agent.process_new_messages(self.conn, brain=mock_brain.analyze)
        approval.approve(self.conn, "M02", "sales_rep")                 # booking confirmed
        approval.edit(self.conn, "M04", "service_advisor", "New text")  # edited
        approval.reject(self.conn, "M15", "sales_rep", "test")          # slot freed

    def tearDown(self):
        self.conn.close()
        self.temp_folder.cleanup()

    def test_message_overview(self):
        self.assertEqual(kpis.message_overview(self.conn), {"total": 30, "new": 0, "handled": 30})

    def test_messages_by_intent(self):
        by_intent = {r["label"]: r["messages"] for r in kpis.count_by(self.conn, "intent")}
        self.assertEqual(by_intent, {"sales_inquiry": 8, "service_booking": 7, "test_drive": 6,
                                     "complaint": 5, "other": 4})

    def test_count_by_refuses_unknown_column(self):
        with self.assertRaises(ValueError):
            kpis.count_by(self.conn, "text; DROP TABLE messages")

    def test_reply_overview(self):
        """KPI 'leads lost without reply'"""
        replies = kpis.reply_overview(self.conn)
        self.assertEqual(replies["counts"]["approved"], 1)
        self.assertEqual(replies["counts"]["edited"], 1)
        self.assertEqual(replies["counts"]["rejected"], 1)
        self.assertEqual(replies["counts"]["pending_approval"], 27)
        self.assertEqual((replies["answered"], replies["handled"]), (2, 30))

    def test_lead_overview(self):
        """KPI 'leads saved in the system' = 100%"""
        leads = kpis.lead_overview(self.conn)
        self.assertEqual((leads["saved"], leads["requests"]), (26, 26))
        self.assertEqual(leads["saved_rate"], 1.0)
        self.assertEqual(leads["high_priority"], 5)

    def test_complaints_list(self):
        self.assertEqual(len(kpis.complaints(self.conn)), 5)

    def test_no_double_bookings(self):
        """KPI 'double-bookings' = 0"""
        self.assertEqual(kpis.double_bookings(self.conn), 0)

    def test_booking_overview(self):
        self.assertEqual(kpis.booking_overview(self.conn),
                         {"held": 5, "confirmed": 2, "cancelled": 1, "expired": 0})  # 8 held - 3 decided

    def test_slots_per_day_adds_up(self):
        total = sum(r["slots"] for r in kpis.slots_per_day(self.conn))
        self.assertEqual(total, 480)

    def test_decision_times(self):
        times = kpis.decision_times(self.conn)
        self.assertEqual(times["decisions"], 3)
        self.assertGreaterEqual(times["average_minutes"], 0)

    def test_intent_accuracy_matches_step_8(self):
        accuracy = kpis.intent_accuracy()
        self.assertEqual((accuracy["correct"], accuracy["total"]), (24, 40))
        self.assertEqual(accuracy["recall"]["complaint"], (3, 7))


if __name__ == "__main__":
    unittest.main()
