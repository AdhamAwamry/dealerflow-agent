"""
Automatic checks for src/agent.py (roadmap step 5b)

Run from the project folder (with .venv active):
    python -m unittest discover tests -v

Each test builds a fresh temporary database with the 30 sample messages
and runs the agent (mock brain) on it. Your real database is not touched.
"""

import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import agent      # noqa: E402
import database   # noqa: E402
import mock_brain  # noqa: E402

ARABIC = re.compile("[ء-ي]")


class AgentTests(unittest.TestCase):

    def setUp(self):
        self.temp_folder = tempfile.TemporaryDirectory()
        self.conn = database.build_database(Path(self.temp_folder.name) / "test.db")
        self.summaries = agent.process_new_messages(self.conn, brain=mock_brain.analyze)

    def tearDown(self):
        self.conn.close()
        self.temp_folder.cleanup()

    # ---------- helpers ----------

    def message(self, message_id):
        return self.conn.execute(
            "SELECT * FROM messages WHERE message_id = ?", (message_id,)).fetchone()

    def lead_of(self, message_id):
        return self.conn.execute(
            "SELECT leads.* FROM leads JOIN messages USING (lead_id) WHERE message_id = ?",
            (message_id,)).fetchone()

    def bookings_of(self, message_id):
        return self.conn.execute(
            """SELECT bookings.*, slots.date, slots.start_time, slots.car_model AS slot_model,
                      slots.status AS slot_status
               FROM bookings JOIN slots USING (slot_id) JOIN messages USING (lead_id)
               WHERE message_id = ?""", (message_id,)).fetchall()

    def logged(self, message_id, action):
        return self.conn.execute(
            "SELECT COUNT(*) FROM action_log WHERE message_id = ? AND action = ?",
            (message_id, action)).fetchone()[0]

    # ---------- whole run ----------

    def test_all_messages_processed_and_waiting_for_approval(self):
        """FR-07 + FR-08: every message gets a draft reply that waits for a human."""
        self.assertEqual(len(self.summaries), 30)
        rows = self.conn.execute("SELECT status, reply_status, draft_reply FROM messages").fetchall()
        for row in rows:
            self.assertEqual(row["status"], "processed")
            self.assertEqual(row["reply_status"], "pending_approval")
            self.assertTrue(row["draft_reply"])

    def test_running_again_does_nothing(self):
        """Messages are processed only once."""
        self.assertEqual(agent.process_new_messages(self.conn, brain=mock_brain.analyze), [])

    def test_held_slots_match_held_bookings(self):
        """KPI 0 double-bookings: every held slot has exactly one held booking."""
        held_slots = self.conn.execute("SELECT COUNT(*) FROM slots WHERE status = 'held'").fetchone()[0]
        held_bookings = self.conn.execute(
            "SELECT COUNT(DISTINCT slot_id) FROM bookings WHERE status = 'held'").fetchone()[0]
        self.assertEqual(held_slots, held_bookings)
        self.assertGreater(held_slots, 0)

    # ---------- UC-05 main flow ----------

    def test_test_drive_slot_is_held(self):
        """M02: Compass, Saturday morning -> Saturday 10:00 held for 2 hours."""
        bookings = self.bookings_of("M02")
        self.assertEqual(len(bookings), 1)
        booking = bookings[0]
        self.assertEqual((booking["status"], booking["slot_status"]), ("held", "held"))
        self.assertEqual((booking["slot_model"], booking["date"], booking["start_time"]),
                         ("Compass", "2026-12-12", "10:00"))
        self.assertIsNotNone(booking["held_until"])
        self.assertEqual(self.logged("M02", "slot_held"), 1)

    def test_exact_time_is_respected(self):
        """M07: service Monday at 11 -> the 11:00 slot."""
        self.assertEqual(self.bookings_of("M07")[0]["start_time"], "11:00")

    # ---------- UC-05 alternative flows ----------

    def test_fully_booked_day_suggests_two_slots(self):
        """M08 (flow 4a): C-Class full on Saturday -> no booking, 2 suggestions."""
        self.assertEqual(self.bookings_of("M08"), [])
        self.assertEqual(self.logged("M08", "slots_suggested"), 1)
        self.assertEqual(self.message("M08")["draft_reply"].count(" at "), 2)

    def test_missing_details_ask_a_question(self):
        """M11 (flow 3a): no car, no day -> clarifying question, no booking."""
        self.assertEqual(self.bookings_of("M11"), [])
        self.assertIn("؟", self.message("M11")["draft_reply"])
        self.assertEqual(self.logged("M11", "asked_for_details"), 1)

    # ---------- other intents ----------

    def test_complaint_is_escalated_with_high_priority(self):
        """FR-06"""
        self.assertEqual(self.lead_of("M05")["priority"], "high")
        self.assertEqual(self.logged("M05", "complaint_escalated"), 1)

    def test_other_messages_create_no_lead(self):
        """Greeting / spam is not a sales lead."""
        self.assertIsNone(self.message("M13")["lead_id"])
        self.assertIsNone(self.message("M29")["lead_id"])

    def test_lead_has_extracted_details(self):
        """FR-03: name and phone saved (Arabic digits converted)."""
        lead = self.lead_of("M24")
        self.assertEqual((lead["name"], lead["phone"]), ("أحمد سمير", "01000000124"))

    def test_reply_language(self):
        """FR-05: English -> English reply, Arabic/Franco -> Arabic reply."""
        self.assertIsNone(ARABIC.search(self.message("M01")["draft_reply"]))
        self.assertIsNotNone(ARABIC.search(self.message("M03")["draft_reply"]))
        self.assertIsNotNone(ARABIC.search(self.message("M06")["draft_reply"]))

    def test_every_step_is_logged(self):
        """NFR-03: each message has at least 'analyzed' and 'reply_drafted' in the log."""
        for action in ("message_analyzed", "reply_drafted"):
            count = self.conn.execute(
                "SELECT COUNT(DISTINCT message_id) FROM action_log WHERE action = ?",
                (action,)).fetchone()[0]
            self.assertEqual(count, 30, msg=action)


class ManualQueueTests(unittest.TestCase):
    """UC-05 exception 2a: if the brain fails, a human takes over."""

    def test_broken_brain_sends_messages_to_manual_queue(self):
        def broken_brain(text, received_at):
            raise ConnectionError("Claude API is not available")

        with tempfile.TemporaryDirectory() as folder:
            conn = database.build_database(Path(folder) / "test.db")
            summaries = agent.process_new_messages(conn, brain=broken_brain)
            self.assertEqual(len(summaries), 30)  # the agent did not stop
            queued = conn.execute(
                "SELECT COUNT(*) FROM messages WHERE status = 'manual_queue'").fetchone()[0]
            self.assertEqual(queued, 30)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0], 0)
            conn.close()


if __name__ == "__main__":
    unittest.main()
