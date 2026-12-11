"""
KPI calculations for the dashboard (roadmap step 9, UC-12 View KPI Dashboard, FR-09)

All numbers come from the database (and the step 8 accuracy test).
The dashboard page (dashboard_app.py) only shows them.

KPIs from the business analysis, section 7:
    Leads lost without reply       -> close to 0%   (reply_overview)
    Leads saved in the system      -> 100%          (lead_overview)
    Double-bookings                -> 0             (double_bookings)
    Correct intent classification  -> above 90%     (intent_accuracy)
    Average first response time    -> under 5 min   (decision_times, see note there)
"""

from datetime import datetime
from statistics import mean, median

INTENTS = ["sales_inquiry", "test_drive", "service_booking", "complaint", "other"]
REPLY_STATES = ["pending_approval", "approved", "edited", "rejected", "manual_queue"]


def _rows(conn, sql, values=()):
    return [dict(row) for row in conn.execute(sql, values).fetchall()]


def _count(conn, sql, values=()):
    return conn.execute(sql, values).fetchone()[0]


# ---------------- messages ----------------

def message_overview(conn):
    total = _count(conn, "SELECT COUNT(*) FROM messages")
    new = _count(conn, "SELECT COUNT(*) FROM messages WHERE status = 'new'")
    return {"total": total, "new": new, "handled": total - new}


def count_by(conn, column):
    """Messages per intent / channel / language (processed messages only for intent)."""
    allowed = {"intent", "channel", "language"}
    if column not in allowed:
        raise ValueError(f"column must be one of {allowed}")
    rows = _rows(conn, f"""SELECT {column} AS label, COUNT(*) AS messages FROM messages
                           WHERE {column} IS NOT NULL GROUP BY {column}
                           ORDER BY messages DESC, label""")
    return rows


def reply_overview(conn):
    """KPI 'leads lost without reply': where every handled message stands now."""
    counts = {state: 0 for state in REPLY_STATES}
    for row in _rows(conn, """SELECT reply_status AS state, COUNT(*) AS n FROM messages
                              WHERE status = 'processed' GROUP BY reply_status"""):
        counts[row["state"]] = row["n"]
    counts["manual_queue"] = _count(conn, "SELECT COUNT(*) FROM messages WHERE status = 'manual_queue'")
    handled = sum(counts.values())
    answered = counts["approved"] + counts["edited"]
    return {
        "counts": counts,
        "handled": handled,
        "answered": answered,
        "answered_rate": answered / handled if handled else None,
        "not_answered": handled - answered,
    }


# ---------------- leads ----------------

def lead_overview(conn):
    """KPI 'leads saved in the system': every real request (not 'other') should be a lead."""
    requests = _count(conn, """SELECT COUNT(*) FROM messages
                               WHERE status = 'processed' AND intent != 'other'""")
    saved = _count(conn, """SELECT COUNT(*) FROM messages
                            WHERE status = 'processed' AND intent != 'other' AND lead_id IS NOT NULL""")
    return {
        "requests": requests,
        "saved": saved,
        "saved_rate": saved / requests if requests else None,
        "high_priority": _count(conn, "SELECT COUNT(*) FROM leads WHERE priority = 'high'"),
    }


def complaints(conn):
    """FR-06: complaints for the manager, newest first."""
    return _rows(conn, """SELECT m.message_id, m.received_at, l.name, l.phone, m.text,
                                 m.reply_status
                          FROM messages m JOIN leads l ON l.lead_id = m.lead_id
                          WHERE l.priority = 'high'
                          ORDER BY m.received_at DESC""")


# ---------------- bookings and slots ----------------

def double_bookings(conn):
    """KPI: slots with more than one active booking. Must always be 0."""
    return _count(conn, """SELECT COUNT(*) FROM (
                               SELECT slot_id FROM bookings WHERE status IN ('held', 'confirmed')
                               GROUP BY slot_id HAVING COUNT(*) > 1)""")


def booking_overview(conn):
    counts = {s: 0 for s in ["held", "confirmed", "cancelled", "expired"]}
    for row in _rows(conn, "SELECT status, COUNT(*) AS n FROM bookings GROUP BY status"):
        counts[row["status"]] = row["n"]
    return counts


def slots_per_day(conn):
    """Free / held / booked slots per day (test drive + service together)."""
    return _rows(conn, """SELECT date, status, COUNT(*) AS slots FROM slots
                          GROUP BY date, status ORDER BY date, status""")


# ---------------- speed ----------------

def decision_times(conn):
    """Minutes from the agent's draft to the staff decision, using real clock times.

    Note: the sample messages have invented 'received' times (11 December), but the
    agent drafts them whenever the demo runs, so 'received -> reply' would be a
    meaningless number in the demo. Draft -> decision is measured for real."""
    rows = _rows(conn, """SELECT d.message_id, d.created_at AS drafted, x.created_at AS decided
                          FROM action_log d
                          JOIN action_log x ON x.message_id = d.message_id
                           AND x.action IN ('reply_approved', 'reply_edited', 'reply_rejected')
                          WHERE d.action = 'reply_drafted'""")
    minutes = []
    for row in rows:
        drafted = datetime.strptime(row["drafted"], "%Y-%m-%d %H:%M:%S")
        decided = datetime.strptime(row["decided"], "%Y-%m-%d %H:%M:%S")
        minutes.append((decided - drafted).total_seconds() / 60)
    return {
        "decisions": len(minutes),
        "average_minutes": mean(minutes) if minutes else None,
        "median_minutes": median(minutes) if minutes else None,
    }


# ---------------- accuracy (step 8) ----------------

def intent_accuracy():
    """Run the step 8 test (40 unseen messages) with the mock brain. Free and fast.
    (The Claude brain is not run here: it would cost money on every page load.)"""
    import evaluate     # imported here so the dashboard still works if this fails
    import mock_brain
    rows = evaluate.load_rows(evaluate.DATA_SETS[1][1])
    scores = evaluate.evaluate(rows, mock_brain.analyze)
    return {
        "accuracy": scores["accuracy"]["intent"],
        "correct": scores["correct"].get("intent", 0),
        "total": scores["total"],
        "target": evaluate.KPI_TARGET,
        "recall": evaluate.recall_per_intent(scores),
    }
