"""
Automatic checks for src/database.py (roadmap step 4)

Run from the project folder (with .venv active):
    python -m unittest discover tests -v

Each test builds its own temporary database, so your real
data/dealerflow.db is never touched.
"""

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

# Let Python find the files in the src/ folder
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import database  # noqa: E402  (import after the path change above)


class DatabaseTests(unittest.TestCase):

    def setUp(self):
        """Runs before EACH test: build a fresh database in a temporary folder."""
        self.temp_folder = tempfile.TemporaryDirectory()
        self.conn = database.build_database(Path(self.temp_folder.name) / "test.db")

    def tearDown(self):
        """Runs after EACH test: close and delete the temporary database."""
        self.conn.close()
        self.temp_folder.cleanup()

    # ---------- helpers ----------

    def count(self, sql):
        return self.conn.execute(sql).fetchone()[0]

    def add_lead(self):
        cursor = self.conn.execute(
            "INSERT INTO leads (created_at, name, intent) VALUES (?, ?, ?)",
            (database.now(), "Test Customer", "test_drive"),
        )
        return cursor.lastrowid

    def add_booking(self, lead_id, slot_id, status="held"):
        self.conn.execute(
            "INSERT INTO bookings (created_at, lead_id, slot_id, status) VALUES (?, ?, ?, ?)",
            (database.now(), lead_id, slot_id, status),
        )

    # ---------- tests ----------

    def test_all_five_tables_exist(self):
        names = {row[0] for row in self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'")}
        for table in ["messages", "leads", "slots", "bookings", "action_log"]:
            self.assertIn(table, names)

    def test_sample_data_is_loaded(self):
        self.assertEqual(self.count("SELECT COUNT(*) FROM messages"), 30)
        self.assertEqual(self.count("SELECT COUNT(*) FROM slots"), 480)
        self.assertEqual(self.count("SELECT COUNT(*) FROM slots WHERE status = 'free'"), 321)
        self.assertEqual(self.count("SELECT COUNT(*) FROM messages WHERE status = 'new'"), 30)

    def test_arabic_text_is_saved_correctly(self):
        text = self.conn.execute(
            "SELECT text FROM messages WHERE message_id = 'M03'").fetchone()["text"]
        self.assertTrue(text.startswith("السلام عليكم"))

    def test_answer_key_is_not_in_database(self):
        """The agent must not see the correct answers (they are only for step 8)."""
        columns = [row["name"] for row in self.conn.execute("PRAGMA table_info(messages)")]
        self.assertNotIn("expected_intent", columns)

    def test_creating_database_is_logged(self):
        """NFR-03: actions are logged."""
        self.assertEqual(
            self.count("SELECT COUNT(*) FROM action_log WHERE action = 'database_created'"), 1)

    def test_no_double_booking(self):
        """KPI: 0 double-bookings. A second active booking for the same slot must fail."""
        lead_1 = self.add_lead()
        lead_2 = self.add_lead()
        self.add_booking(lead_1, "S001")
        with self.assertRaises(sqlite3.IntegrityError):
            self.add_booking(lead_2, "S001")

    def test_cancelled_slot_can_be_booked_again(self):
        """After a booking is cancelled, the same slot can be booked by someone else."""
        lead_1 = self.add_lead()
        lead_2 = self.add_lead()
        self.add_booking(lead_1, "S001", status="cancelled")
        self.add_booking(lead_2, "S001")  # must NOT raise an error
        self.assertEqual(self.count("SELECT COUNT(*) FROM bookings"), 2)

    def test_unknown_intent_is_rejected(self):
        """FR-02: only the 5 known intents are allowed."""
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO leads (created_at, intent) VALUES (?, ?)",
                (database.now(), "buy_pizza"))

    def test_booking_needs_a_real_slot(self):
        """A booking cannot point to a slot that does not exist."""
        lead = self.add_lead()
        with self.assertRaises(sqlite3.IntegrityError):
            self.add_booking(lead, "S999")


if __name__ == "__main__":
    unittest.main()
