"""
Human approval step (roadmap step 6, UC-09 Approve / Edit Reply, FR-08)

The agent only DRAFTS replies. A staff member decides:
    approve  -> reply is final; a held booking becomes confirmed, the slot becomes booked
    edit     -> staff change the text, then the same as approve (UC-05 flow 6a)
    reject   -> nothing is sent; a held booking is cancelled and the slot is free again
A held slot that nobody approves within 2 hours expires and is freed (UC-05 flow 6b).

Each reply goes to the right person:
    sales inquiry, test drive, other -> Sales Representative
    service booking                  -> Service Advisor
    complaint                        -> Customer Service (UC-11)

Note: replies are not really sent yet. Connecting WhatsApp / Facebook is FR-10 (future).
"""

from datetime import datetime

import database

ROLES = {
    "sales_rep": "Sales Representative",
    "service_advisor": "Service Advisor",
    "customer_service": "Customer Service",
}

REVIEWER_FOR_INTENT = {
    "sales_inquiry": "sales_rep",
    "test_drive": "sales_rep",
    "other": "sales_rep",
    "service_booking": "service_advisor",
    "complaint": "customer_service",
}


class ApprovalError(Exception):
    """A decision that is not allowed (wrong person, already decided, hold expired, ...)."""


# ============================================================
# Reading the queue
# ============================================================

def expire_old_holds(conn, now=None):
    """UC-05 flow 6b: release held slots whose 2 hours are over. Returns how many."""
    now = now or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    expired = conn.execute(
        "SELECT * FROM bookings WHERE status = 'held' AND held_until < ?", (now,)).fetchall()
    for booking in expired:
        conn.execute("UPDATE bookings SET status = 'expired' WHERE booking_id = ?",
                     (booking["booking_id"],))
        conn.execute("UPDATE slots SET status = 'free' WHERE slot_id = ?", (booking["slot_id"],))
        database.log_action(conn, "system", "hold_expired", lead_id=booking["lead_id"],
                            booking_id=booking["booking_id"],
                            details=f"{booking['slot_id']} released (no approval within 2 hours)")
    conn.commit()
    return len(expired)


def pending_messages(conn, role=None):
    """Draft replies waiting for a decision. Complaints (high priority) first, then oldest first.
    role = 'sales_rep' / 'service_advisor' / 'customer_service', or None for all."""
    rows = conn.execute(
        """SELECT m.*, l.name, l.phone, l.priority,
                  b.booking_id, b.status AS booking_status, b.held_until,
                  s.slot_type, s.car_model AS slot_model, s.date AS slot_date,
                  s.start_time AS slot_time
           FROM messages m
           LEFT JOIN leads l ON l.lead_id = m.lead_id
           LEFT JOIN bookings b ON b.lead_id = m.lead_id AND b.status IN ('held', 'expired')
           LEFT JOIN slots s ON s.slot_id = b.slot_id
           WHERE m.reply_status = 'pending_approval'
           ORDER BY (l.priority = 'high') DESC, m.received_at""").fetchall()
    if role:
        rows = [r for r in rows if REVIEWER_FOR_INTENT[r["intent"]] == role]
    return rows


def recent_decisions(conn, limit=10):
    """The latest decisions, for the history list on the screen."""
    return conn.execute(
        """SELECT created_at, actor, action, message_id, details FROM action_log
           WHERE action IN ('reply_approved', 'reply_edited', 'reply_rejected')
           ORDER BY log_id DESC LIMIT ?""", (limit,)).fetchall()


# ============================================================
# Decisions
# ============================================================

def _pending_message(conn, message_id, role):
    """Get the message and check that this person may decide on it now."""
    message = conn.execute("SELECT * FROM messages WHERE message_id = ?", (message_id,)).fetchone()
    if message is None:
        raise ApprovalError(f"Message {message_id} does not exist.")
    if message["reply_status"] != "pending_approval":
        raise ApprovalError(f"Message {message_id} was already decided ({message['reply_status']}).")
    reviewer = REVIEWER_FOR_INTENT[message["intent"]]
    if role != reviewer:
        raise ApprovalError(f"Message {message_id} ({message['intent']}) must be decided by "
                            f"the {ROLES[reviewer]}, not the {ROLES.get(role, role)}.")
    return message


def _open_booking(conn, lead_id):
    """The booking the agent held for this lead (held, or expired meanwhile)."""
    if lead_id is None:
        return None
    return conn.execute(
        "SELECT * FROM bookings WHERE lead_id = ? AND status IN ('held', 'expired')",
        (lead_id,)).fetchone()


def _accept(conn, message, role, final_text, decision):
    """Shared by approve() and edit(): confirm the booking and save the final reply."""
    message_id, lead_id = message["message_id"], message["lead_id"]
    booking = _open_booking(conn, lead_id)

    # Check first, change later: if the hold expired, the promised time may be gone.
    if booking and booking["status"] == "expired":
        raise ApprovalError(
            f"The 2-hour hold for message {message_id} expired and the slot was released. "
            "Reject this draft so the customer can be offered a new time.")

    if booking:
        conn.execute("UPDATE bookings SET status = 'confirmed' WHERE booking_id = ?",
                     (booking["booking_id"],))
        conn.execute("UPDATE slots SET status = 'booked' WHERE slot_id = ?", (booking["slot_id"],))
        database.log_action(conn, role, "booking_confirmed", message_id=message_id,
                            lead_id=lead_id, booking_id=booking["booking_id"],
                            details=booking["slot_id"])

    conn.execute("UPDATE messages SET final_reply = ?, reply_status = ? WHERE message_id = ?",
                 (final_text, decision, message_id))
    if lead_id is not None:
        conn.execute("UPDATE leads SET status = 'in_progress' WHERE lead_id = ?", (lead_id,))

    if decision == "edited":  # UC-05 flow 6a: log the change, keep the original draft
        details = f"original draft: {message['draft_reply']}"
    else:
        details = ""
    database.log_action(conn, role, f"reply_{decision}", message_id=message_id,
                        lead_id=lead_id, details=details)
    database.log_action(conn, "system", "reply_sent", message_id=message_id, lead_id=lead_id,
                        details="simulated: no WhatsApp/Facebook connection yet (FR-10)")
    conn.commit()


def approve(conn, message_id, role):
    """Approve the draft as it is."""
    expire_old_holds(conn)
    message = _pending_message(conn, message_id, role)
    _accept(conn, message, role, message["draft_reply"], "approved")


def edit(conn, message_id, role, new_text):
    """Change the reply text, then approve it (UC-05 flow 6a)."""
    new_text = (new_text or "").strip()
    if not new_text:
        raise ApprovalError("The reply cannot be empty.")
    expire_old_holds(conn)
    message = _pending_message(conn, message_id, role)
    if new_text == message["draft_reply"].strip():
        _accept(conn, message, role, message["draft_reply"], "approved")  # nothing changed
    else:
        _accept(conn, message, role, new_text, "edited")


def reject(conn, message_id, role, reason=""):
    """Do not send the reply. A held booking is cancelled, so the slot is free again."""
    expire_old_holds(conn)
    message = _pending_message(conn, message_id, role)
    message_id, lead_id = message["message_id"], message["lead_id"]

    booking = _open_booking(conn, lead_id)
    if booking and booking["status"] == "held":
        conn.execute("UPDATE bookings SET status = 'cancelled' WHERE booking_id = ?",
                     (booking["booking_id"],))
        conn.execute("UPDATE slots SET status = 'free' WHERE slot_id = ?", (booking["slot_id"],))
        database.log_action(conn, role, "booking_cancelled", message_id=message_id,
                            lead_id=lead_id, booking_id=booking["booking_id"],
                            details=f"{booking['slot_id']} is free again")

    conn.execute("UPDATE messages SET reply_status = 'rejected' WHERE message_id = ?",
                 (message_id,))
    database.log_action(conn, role, "reply_rejected", message_id=message_id, lead_id=lead_id,
                        details=reason.strip() or "no reason given")
    conn.commit()
