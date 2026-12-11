"""
Automatic checks for src/approval.py (roadmap step 6a)

Run from the project folder (with .venv active):
    python -m unittest discover tests -v

Each test: fresh temporary database -> agent drafts all 30 replies -> test a decision.
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import agent       # noqa: E402
import approval    # noqa: E402
import database    # noqa: E402
import mock_brain  # noqa: E402
from approval import ApprovalError  # noqa: E402


class ApprovalTests(unittest.TestCase):

    def setUp(self):
        self.temp_folder = tempfile.TemporaryDirectory()
        self.conn = database.build_database(Path(self.temp_folder.name) / "test.db")
        agent.process_new_messages(self.conn, brain=mock_brain.analyze)

    def tearDown(self):
        self.conn.close()
        self.temp_folder.cleanup()

    # ---------- helpers ----------

    def message(self, message_id):
        return self.conn.execute(
            "SELECT * FROM messages WHERE message_id = ?", (message_id,)).fetchone()

    def booking(self, message_id):
        return self.conn.execute(
            """SELECT b.status, s.status AS slot_status, s.slot_id
               FROM bookings b JOIN slots s USING (slot_id) JOIN messages m USING (lead_id)
               WHERE m.message_id = ?""", (message_id,)).fetchone()

    def logged(self, message_id, action):
        return self.conn.execute(
            "SELECT details FROM action_log WHERE message_id = ? AND action = ?",
            (message_id, action)).fetchall()

    # ---------- the queue ----------

    def test_queue_per_role(self):
        """UC-09: each reply goes to the right person."""
        self.assertEqual(len(approval.pending_messages(self.conn)), 30)
        self.assertEqual(len(approval.pending_messages(self.conn, "sales_rep")), 18)
        self.assertEqual(len(approval.pending_messages(self.conn, "service_advisor")), 7)
        self.assertEqual(len(approval.pending_messages(self.conn, "customer_service")), 5)

    def test_complaints_come_first(self):
        """FR-06: high priority first."""
        first = approval.pending_messages(self.conn)[0]
        self.assertEqual(first["intent"], "complaint")

    def test_queue_shows_held_slot(self):
        row = next(r for r in approval.pending_messages(self.conn) if r["message_id"] == "M02")
        self.assertEqual((row["slot_date"], row["slot_time"]), ("2026-12-12", "10:00"))

    # ---------- approve ----------

    def test_approve_confirms_booking(self):
        approval.approve(self.conn, "M02", "sales_rep")
        message = self.message("M02")
        self.assertEqual(message["reply_status"], "approved")
        self.assertEqual(message["final_reply"], message["draft_reply"])
        self.assertEqual(tuple(self.booking("M02"))[:2], ("confirmed", "booked"))
        self.assertEqual(len(self.logged("M02", "reply_approved")), 1)
        self.assertEqual(len(self.logged("M02", "reply_sent")), 1)

    def test_approve_without_booking(self):
        """A sales question has no booking; approving still works."""
        approval.approve(self.conn, "M01", "sales_rep")
        self.assertEqual(self.message("M01")["reply_status"], "approved")

    # ---------- edit ----------

    def test_edit_saves_new_text_and_keeps_original_in_log(self):
        """UC-05 flow 6a"""
        original = self.message("M04")["draft_reply"]
        approval.edit(self.conn, "M04", "service_advisor", "Hello Mona! See you Tuesday at 9:00.")
        message = self.message("M04")
        self.assertEqual(message["reply_status"], "edited")
        self.assertEqual(message["final_reply"], "Hello Mona! See you Tuesday at 9:00.")
        self.assertEqual(self.booking("M04")["status"], "confirmed")
        self.assertIn(original, self.logged("M04", "reply_edited")[0]["details"])

    def test_edit_without_changes_counts_as_approve(self):
        approval.edit(self.conn, "M04", "service_advisor", self.message("M04")["draft_reply"])
        self.assertEqual(self.message("M04")["reply_status"], "approved")

    def test_empty_edit_is_refused(self):
        with self.assertRaises(ApprovalError):
            approval.edit(self.conn, "M04", "service_advisor", "   ")

    # ---------- reject ----------

    def test_reject_frees_the_slot(self):
        approval.reject(self.conn, "M15", "sales_rep", "customer already called us")
        self.assertEqual(self.message("M15")["reply_status"], "rejected")
        self.assertEqual(tuple(self.booking("M15"))[:2], ("cancelled", "free"))
        self.assertEqual(self.logged("M15", "reply_rejected")[0]["details"],
                         "customer already called us")

    # ---------- safety rules ----------

    def test_wrong_person_cannot_decide(self):
        """A complaint is for Customer Service, not the Sales Rep."""
        with self.assertRaises(ApprovalError):
            approval.approve(self.conn, "M05", "sales_rep")
        self.assertEqual(self.message("M05")["reply_status"], "pending_approval")

    def test_cannot_decide_twice(self):
        approval.approve(self.conn, "M01", "sales_rep")
        with self.assertRaises(ApprovalError):
            approval.reject(self.conn, "M01", "sales_rep")

    def test_unknown_message(self):
        with self.assertRaises(ApprovalError):
            approval.approve(self.conn, "M99", "sales_rep")

    # ---------- UC-05 flow 6b: hold expires after 2 hours ----------

    def test_expired_hold_frees_slot_and_blocks_approval(self):
        expired = approval.expire_old_holds(self.conn, now="2099-01-01 00:00:00")
        self.assertEqual(expired, 8)  # all 8 held bookings
        self.assertEqual(tuple(self.booking("M02"))[:2], ("expired", "free"))
        with self.assertRaises(ApprovalError):
            approval.approve(self.conn, "M02", "sales_rep")
        approval.reject(self.conn, "M02", "sales_rep", "hold expired")  # rejecting still works
        self.assertEqual(self.message("M02")["reply_status"], "rejected")

    def test_fresh_holds_do_not_expire(self):
        self.assertEqual(approval.expire_old_holds(self.conn), 0)


if __name__ == "__main__":
    unittest.main()
