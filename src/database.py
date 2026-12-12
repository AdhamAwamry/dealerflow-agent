"""
CarService Agent database (roadmap step 4)

One SQLite file (data/dealerflow.db) with 5 tables:
    messages    - every customer message + what the agent did with it  (FR-01, FR-05, FR-08)
    leads       - customers we should follow up                        (FR-03, FR-07)
    slots       - test-drive and service times                          (FR-04)
    bookings    - a lead booked into a slot                             (FR-04)
    action_log  - every action by the agent or a human                  (NFR-03)

Run it from the project folder (with .venv active):
    python src/database.py

WARNING: running this file DELETES the old database and builds a fresh one
from the sample data in data/messages.csv and data/slots.csv.
That is fine now, because version 1 only uses fake test data.
"""

import csv
import sqlite3
from datetime import datetime
from pathlib import Path

# ---------------- File locations ----------------

PROJECT_FOLDER = Path(__file__).resolve().parent.parent
DATA_FOLDER = PROJECT_FOLDER / "data"
DB_FILE = DATA_FOLDER / "dealerflow.db"
MESSAGES_CSV = DATA_FOLDER / "messages.csv"
SLOTS_CSV = DATA_FOLDER / "slots.csv"

# ---------------- Table design ----------------
# CHECK (...) = only these values are allowed. This keeps the data clean.
# REFERENCES  = a link to another table (foreign key).

SCHEMA = """
CREATE TABLE leads (
    lead_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at  TEXT NOT NULL,
    name        TEXT,
    phone       TEXT,
    brand       TEXT,
    car_model   TEXT,
    intent      TEXT NOT NULL
                CHECK (intent IN ('sales_inquiry', 'test_drive', 'service_booking',
                                  'complaint', 'other')),
    priority    TEXT NOT NULL DEFAULT 'normal'
                CHECK (priority IN ('normal', 'high')),        -- FR-06: complaints = high
    status      TEXT NOT NULL DEFAULT 'new'
                CHECK (status IN ('new', 'in_progress', 'closed'))
);

CREATE TABLE messages (
    message_id   TEXT PRIMARY KEY,
    received_at  TEXT NOT NULL,
    channel      TEXT NOT NULL,
    language     TEXT,
    text         TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'new'
                 CHECK (status IN ('new', 'processed', 'manual_queue')),  -- manual_queue: UC-05 exception 2a
    -- filled in by the agent (step 5):
    intent       TEXT
                 CHECK (intent IN ('sales_inquiry', 'test_drive', 'service_booking',
                                   'complaint', 'other')),               -- FR-02
    lead_id      INTEGER REFERENCES leads(lead_id),
    draft_reply  TEXT,                                                    -- FR-05
    -- filled in by the human approval step (step 6):
    final_reply  TEXT,
    reply_status TEXT
                 CHECK (reply_status IN ('pending_approval', 'approved', 'edited',
                                         'rejected', 'sent'))             -- FR-08
);

CREATE TABLE slots (
    slot_id     TEXT PRIMARY KEY,
    slot_type   TEXT NOT NULL CHECK (slot_type IN ('test_drive', 'service')),
    brand       TEXT NOT NULL,
    car_model   TEXT,                 -- empty for service slots (any model of the brand)
    date        TEXT NOT NULL,        -- YYYY-MM-DD
    start_time  TEXT NOT NULL,        -- HH:MM
    end_time    TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'free'
                CHECK (status IN ('free', 'held', 'booked'))   -- held = waiting for approval
);

CREATE TABLE bookings (
    booking_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at  TEXT NOT NULL,
    lead_id     INTEGER NOT NULL REFERENCES leads(lead_id),
    slot_id     TEXT NOT NULL REFERENCES slots(slot_id),
    status      TEXT NOT NULL DEFAULT 'held'
                CHECK (status IN ('held', 'confirmed', 'cancelled', 'expired')),
    held_until  TEXT                  -- UC-05 flow 6b: release after 2 hours without approval
);

-- KPI "0 double-bookings": the database itself refuses a second active
-- booking (held or confirmed) for the same slot.
CREATE UNIQUE INDEX one_active_booking_per_slot
    ON bookings (slot_id) WHERE status IN ('held', 'confirmed');

CREATE TABLE action_log (
    log_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at  TEXT NOT NULL,
    actor       TEXT NOT NULL,        -- 'agent', 'system', 'sales_rep', 'service_advisor', ...
    action      TEXT NOT NULL,        -- for example 'classified_intent', 'reply_approved'
    message_id  TEXT REFERENCES messages(message_id),
    lead_id     INTEGER REFERENCES leads(lead_id),
    booking_id  INTEGER REFERENCES bookings(booking_id),
    details     TEXT
);
"""


# ---------------- Helper functions ----------------

def now():
    """Current date and time as text, for example '2026-12-11 14:05:00'."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_connection(db_path=DB_FILE):
    """Open the database. Rows can be read by column name: row['text']."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")  # SQLite checks links only when this is ON
    return conn


def create_tables(conn):
    """Create all 5 tables (on an empty database)."""
    conn.executescript(SCHEMA)


def log_action(conn, actor, action, message_id=None, lead_id=None,
               booking_id=None, details=""):
    """NFR-03: write one row to the action log."""
    conn.execute(
        """INSERT INTO action_log
           (created_at, actor, action, message_id, lead_id, booking_id, details)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (now(), actor, action, message_id, lead_id, booking_id, details),
    )


# ---------------- Load sample data ----------------

def load_messages(conn, csv_path=MESSAGES_CSV):
    """FR-01: load customer messages as 'new'.
    The answer key (expected_* columns) is NOT loaded: the agent must not see it.
    It is only used for testing in roadmap step 8."""
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        conn.execute(
            """INSERT INTO messages (message_id, received_at, channel, language, text)
               VALUES (?, ?, ?, ?, ?)""",
            (row["message_id"], row["received_at"], row["channel"],
             row["language"], row["text"]),
        )
    return len(rows)


def load_slots(conn, csv_path=SLOTS_CSV):
    """FR-04: load test-drive and service slots.
    Slots marked 'booked' in the CSV were booked by other customers
    before our system started, so they have no row in the bookings table."""
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        conn.execute(
            """INSERT INTO slots
               (slot_id, slot_type, brand, car_model, date, start_time, end_time, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (row["slot_id"], row["slot_type"], row["brand"],
             row["car_model"] or None,  # empty text -> NULL (no value)
             row["date"], row["start_time"], row["end_time"], row["status"]),
        )
    return len(rows)


def build_database(db_path=DB_FILE):
    """Delete the old database and build a fresh one with the sample data."""
    db_path = Path(db_path)
    db_path.unlink(missing_ok=True)  # delete the old file if it exists

    conn = get_connection(db_path)
    create_tables(conn)
    message_count = load_messages(conn)
    slot_count = load_slots(conn)
    log_action(conn, "system", "database_created",
               details=f"loaded {message_count} messages and {slot_count} slots")
    conn.commit()  # save everything
    return conn


def print_summary(conn):
    """Show how many rows each table has."""
    print("Database:", DB_FILE)
    for table in ["messages", "leads", "slots", "bookings", "action_log"]:
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table:<11} {count:>4} rows")
    free = conn.execute("SELECT COUNT(*) FROM slots WHERE status = 'free'").fetchone()[0]
    print(f"  (free slots: {free})")


if __name__ == "__main__":
    connection = build_database()
    print_summary(connection)
    connection.close()
