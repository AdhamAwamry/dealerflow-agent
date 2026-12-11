"""
DealerFlow AI agent, version 1 (roadmap step 5)

For every NEW message in the database:
    1. analyze   - the brain finds intent + details        (FR-02, FR-03)
    2. lead      - save the customer as a lead              (FR-07)
    3. slots     - check free slots, hold one or suggest 2  (FR-04, UC-05/UC-06/UC-07)
    4. reply     - draft a polite reply in their language   (FR-05)
    5. save      - reply waits for human approval           (FR-08, step 6)
Complaints are escalated with high priority (FR-06).
Every action is written to the action log (NFR-03).

Run from the project folder (with .venv active):
    python src/database.py   # fresh database with the 30 sample messages
    python src/agent.py      # the agent processes all new messages

Setting USE_MOCK (in .env or as environment variable):
    true  -> rule-based mock brain (default, no API key needed)
    false -> real Claude API (claude_brain.py, needs ANTHROPIC_API_KEY in .env)
"""

import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

import database
import mock_brain

HOLD_HOURS = 2  # UC-05 flow 6b: a held slot is released after 2 hours without approval


# ============================================================
# Settings
# ============================================================

def read_env_file(path=database.PROJECT_FOLDER / ".env"):
    """Read KEY=value lines from the .env file (if it exists)."""
    settings = {}
    if Path(path).exists():
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                settings[key.strip()] = value.strip()
    return settings


def use_mock():
    value = os.environ.get("USE_MOCK") or read_env_file().get("USE_MOCK", "true")
    return value.lower() != "false"


def get_api_key():
    """The Anthropic API key from the environment or the .env file (never from the code)."""
    return os.environ.get("ANTHROPIC_API_KEY") or read_env_file().get("ANTHROPIC_API_KEY") or None


def get_brain():
    """Choose the brain. Both brains return the same dictionary (see mock_brain.py)."""
    if use_mock():
        return mock_brain.analyze

    api_key = get_api_key()
    if not api_key:
        raise RuntimeError(
            "USE_MOCK=false but no API key found. Add a line ANTHROPIC_API_KEY=... "
            "to your .env file (or set USE_MOCK=true to use the mock brain).")
    import anthropic      # only needed in real mode
    import claude_brain
    return claude_brain.ClaudeBrain(anthropic.Anthropic(api_key=api_key)).analyze


# ============================================================
# Slots (FR-04)
# ============================================================

def slot_datetime(slot):
    return datetime.strptime(f"{slot['date']} {slot['start_time']}", "%Y-%m-%d %H:%M")


def free_slots(conn, slot_type, brand, model):
    """All free slots for this kind of request, earliest first.
    Test drive = this exact demo car. Service = the workshop of this brand."""
    sql = "SELECT * FROM slots WHERE status = 'free' AND slot_type = ? AND brand = ?"
    values = [slot_type, brand]
    if slot_type == "test_drive":
        sql += " AND car_model = ?"
        values.append(model)
    sql += " ORDER BY date, start_time"
    return conn.execute(sql, values).fetchall()


def car_is_offered_for_test_drive(conn, brand, model):
    """Do we have a demo car of this model at all (free or not)?"""
    row = conn.execute(
        "SELECT 1 FROM slots WHERE slot_type = 'test_drive' AND brand = ? AND car_model = ?",
        (brand, model)).fetchone()
    return row is not None


def in_period(slot, period):
    if period == "morning":
        return slot["start_time"] < "12:00"
    if period == "afternoon":
        return slot["start_time"] >= "12:00"
    return True


def find_slot(conn, slot_type, brand, model, wanted_date, wanted_time, period, received_at):
    """Decide what to offer. Returns one of:
        {"kind": "hold", "slot": slot}              - this slot matches the request
        {"kind": "alternatives", "slots": [s1, s2]} - UC-05 flow 4a: 2 nearest free slots
        {"kind": "none"}                            - no free slot at all
    """
    after = datetime.strptime(received_at[:16], "%Y-%m-%d %H:%M")
    candidates = [s for s in free_slots(conn, slot_type, brand, model) if slot_datetime(s) > after]

    same_day = [s for s in candidates if s["date"] == wanted_date]
    if wanted_time:
        matching = [s for s in same_day if s["start_time"] == wanted_time]
    else:
        matching = [s for s in same_day if in_period(s, period)]
    if matching:
        return {"kind": "hold", "slot": matching[0]}

    if not candidates:
        return {"kind": "none"}

    # The nearest free slots to the time the customer asked for
    default_time = {"morning": "10:00", "afternoon": "14:00"}.get(period, "12:00")
    target = datetime.strptime(f"{wanted_date} {wanted_time or default_time}", "%Y-%m-%d %H:%M")
    nearest = sorted(candidates, key=lambda s: abs(slot_datetime(s) - target))[:2]
    return {"kind": "alternatives", "slots": sorted(nearest, key=slot_datetime)}


def hold_slot(conn, lead_id, slot, message_id):
    """Reserve the slot temporarily until a human approves (UC-05 step 5).
    The database refuses a second active booking for the same slot (KPI: 0 double-bookings)."""
    held_until = (datetime.now() + timedelta(hours=HOLD_HOURS)).strftime("%Y-%m-%d %H:%M:%S")
    cursor = conn.execute(
        """INSERT INTO bookings (created_at, lead_id, slot_id, status, held_until)
           VALUES (?, ?, ?, 'held', ?)""",
        (database.now(), lead_id, slot["slot_id"], held_until))
    conn.execute("UPDATE slots SET status = 'held' WHERE slot_id = ?", (slot["slot_id"],))
    database.log_action(conn, "agent", "slot_held", message_id=message_id, lead_id=lead_id,
                        booking_id=cursor.lastrowid,
                        details=f"{slot['slot_id']} {slot['date']} {slot['start_time']}, "
                                f"held until {held_until}")


# ============================================================
# Reply text (FR-05)
# ============================================================

EN_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
AR_DAYS = ["الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
EN_MONTHS = ["January", "February", "March", "April", "May", "June", "July",
             "August", "September", "October", "November", "December"]
AR_MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو",
             "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def slot_text(slot, lang):
    """'Saturday 12 December at 10:00'  /  'السبت 12 ديسمبر الساعة 10:00'"""
    when = slot_datetime(slot)
    if lang == "en":
        return f"{EN_DAYS[when.weekday()]} {when.day} {EN_MONTHS[when.month - 1]} at {slot['start_time']}"
    return f"{AR_DAYS[when.weekday()]} {when.day} {AR_MONTHS[when.month - 1]} الساعة {slot['start_time']}"


def car_text(brand, model):
    if brand and model:
        return f"{brand} {model}"
    return brand or ""


def greeting(name, lang):
    if lang == "en":
        return f"Hello {name}!" if name else "Hello!"
    return f"أهلاً يا {name}!" if name else "أهلاً بحضرتك!"


def draft_reply(intent, lang, name, car, outcome):
    """Build the reply text. lang = 'en' or 'ar' (Egyptian Arabic).
    outcome = result of the slot check, or a 'missing' note, or None."""
    en = lang == "en"
    hello = greeting(name, lang)
    kind = outcome["kind"] if outcome else None

    if intent == "complaint":
        return hello + (
            " We are very sorry for this experience. Your message has been sent to our "
            "customer service team with high priority, and they will contact you as soon as possible."
            if en else
            " إحنا آسفين جداً على اللي حصل. رسالتك اتبعتت لفريق خدمة العملاء بأولوية عالية، "
            "وهيتواصلوا معاك في أقرب وقت.")

    if intent == "sales_inquiry":
        return hello + (
            f" Thank you for your interest in {'the ' + car if car else 'our cars'}. One of our sales "
            "representatives will send you the latest prices and offers shortly. "
            "Would you like to book a test drive?"
            if en else
            f" شكراً لاهتمامك بـ{car if car else 'عربياتنا'}. واحد من مستشاري المبيعات هيبعتلك "
            "أحدث الأسعار والعروض حالاً. تحب نحجزلك تجربة قيادة؟")

    if intent in ("test_drive", "service_booking"):
        test = intent == "test_drive"

        if kind == "missing":  # UC-05 flow 3a: ask a clarifying question
            missing = outcome["missing"]
            if en:
                start = " We'd be happy to arrange a test drive!" if test else " We'd be happy to book your service!"
                question = {("car", "day"): " Which car model would you like, and which day suits you?",
                            ("car",): " Which car model is it?",
                            ("day",): " Which day suits you?"}[tuple(missing)]
            else:
                start = " يسعدنا نرتبلك تجربة قيادة!" if test else " يسعدنا نحجزلك معاد صيانة!"
                question = {("car", "day"): " أنهي عربية، وأنهي يوم يناسبك؟",
                            ("car",): " أنهي موديل؟",
                            ("day",): " أنهي يوم يناسبك؟"}[tuple(missing)]
            return hello + start + question

        if kind == "hold":
            when = slot_text(outcome["slot"], lang)
            if en:
                what = f"a test drive of the {car}" if test else f"a service appointment for your {car}"
                return (f"{hello} We have reserved {what} on {when}. "
                        f"Please reply \"yes\" to confirm. We will keep this time for you for {HOLD_HOURS} hours.")
            what = f"تجربة قيادة {car}" if test else f"معاد صيانة لعربيتك {car}"
            return (f"{hello} حجزنالك {what} يوم {when}. "
                    "من فضلك رد بـ\"تمام\" للتأكيد. هنحجزلك المعاد ده لمدة ساعتين.")

        if kind == "alternatives":  # UC-05 flow 4a
            times = [slot_text(s, lang) for s in outcome["slots"]]
            if en:
                return (f"{hello} Sorry, the time you asked for is not available. "
                        f"The nearest free times are: {' or '.join(times)}. Which one suits you?")
            return (f"{hello} للأسف المعاد اللي طلبته مش متاح. "
                    f"أقرب مواعيد فاضية: {' أو '.join(times)}. أنهي معاد يناسبك؟")

        # kind == "none" or "not_offered": a human must help
        return hello + (
            f" Thank you for your request{' for the ' + car if car else ''}. There is no free time "
            "available right now, so one of our team will call you to arrange it."
            if en else
            f" شكراً لطلبك{' ' + car if car else ''}. مفيش مواعيد فاضية دلوقتي، "
            "وحد من فريقنا هيكلمك يرتب معاك.")

    # intent == "other": greeting, unclear, spam, ...
    return hello + (
        " Thank you for contacting us. How can we help you? For example: car prices, "
        "a test drive, or a service booking."
        if en else
        " شكراً لتواصلك معانا. نقدر نساعدك إزاي؟ مثلاً: أسعار العربيات، تجربة قيادة، أو حجز صيانة.")


# ============================================================
# Process one message
# ============================================================

def create_lead(conn, result, message_id):
    """FR-07: save the customer. Complaints get high priority (FR-06)."""
    priority = "high" if result["intent"] == "complaint" else "normal"
    cursor = conn.execute(
        """INSERT INTO leads (created_at, name, phone, brand, car_model, intent, priority)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (database.now(), result["name"], result["phone"], result["brand"],
         "; ".join(result["models"]) or None, result["intent"], priority))
    lead_id = cursor.lastrowid
    database.log_action(conn, "agent", "lead_created", message_id=message_id, lead_id=lead_id,
                        details=f"intent={result['intent']}, priority={priority}")
    return lead_id


def check_slots(conn, result, lead_id, message, slot_type):
    """FR-04: decide what to offer for a test drive or service request."""
    model = result["models"][0] if result["models"] else None
    missing = []
    if (slot_type == "test_drive" and not model) or (slot_type == "service" and not result["brand"]):
        missing.append("car")
    if not result["date"]:
        missing.append("day")
    if missing:
        database.log_action(conn, "agent", "asked_for_details", message_id=message["message_id"],
                            lead_id=lead_id, details="missing: " + ", ".join(missing))
        return {"kind": "missing", "missing": missing}

    if slot_type == "test_drive" and not car_is_offered_for_test_drive(conn, result["brand"], model):
        database.log_action(conn, "agent", "no_demo_car", message_id=message["message_id"],
                            lead_id=lead_id, details=f"{result['brand']} {model}")
        return {"kind": "not_offered"}

    outcome = find_slot(conn, slot_type, result["brand"], model, result["date"],
                        result["time"], result["period"], message["received_at"])
    if outcome["kind"] == "hold":
        hold_slot(conn, lead_id, outcome["slot"], message["message_id"])
    elif outcome["kind"] == "alternatives":
        database.log_action(conn, "agent", "slots_suggested", message_id=message["message_id"],
                            lead_id=lead_id,
                            details=", ".join(f"{s['slot_id']} {s['date']} {s['start_time']}"
                                              for s in outcome["slots"]))
    return outcome


def process_message(conn, message, brain):
    """Run the whole agent for one message. Returns a short summary for printing."""
    message_id = message["message_id"]

    # 1. Analyze (FR-02, FR-03)
    result = brain(message["text"], message["received_at"])
    database.log_action(conn, "agent", "message_analyzed", message_id=message_id,
                        details=json.dumps(result, ensure_ascii=False))
    intent = result["intent"]

    # 2. Lead (FR-07). 'other' (greeting, spam, job question) is not a sales lead.
    lead_id = create_lead(conn, result, message_id) if intent != "other" else None

    # 3. Escalate complaints (FR-06)
    if intent == "complaint":
        database.log_action(conn, "agent", "complaint_escalated", message_id=message_id,
                            lead_id=lead_id, details="sent to customer service, high priority")

    # 4. Slots (FR-04)
    outcome = None
    if intent == "test_drive":
        outcome = check_slots(conn, result, lead_id, message, "test_drive")
    elif intent == "service_booking":
        outcome = check_slots(conn, result, lead_id, message, "service")

    # 5. Draft reply (FR-05): English customers get English, all others Egyptian Arabic
    lang = "en" if result["language"] == "en" else "ar"
    model = result["models"][0] if result["models"] else None
    reply = draft_reply(intent, lang, result["name"], car_text(result["brand"], model), outcome)

    # 6. Save: the reply waits for a human (FR-08, step 6)
    conn.execute(
        """UPDATE messages
           SET status = 'processed', intent = ?, lead_id = ?, draft_reply = ?,
               reply_status = 'pending_approval'
           WHERE message_id = ?""",
        (intent, lead_id, reply, message_id))
    database.log_action(conn, "agent", "reply_drafted", message_id=message_id, lead_id=lead_id,
                        details=f"language={lang}, waiting for approval")

    return {"message_id": message_id, "intent": intent,
            "car": car_text(result["brand"], model) or "-",
            "action": outcome["kind"] if outcome else "-", "reply": reply}


def process_new_messages(conn, brain=None):
    """Process every message with status 'new'. Each message is saved on its own:
    if one fails, it goes to the manual queue (UC-05 exception 2a) and the agent continues."""
    brain = brain or get_brain()
    messages = conn.execute(
        "SELECT * FROM messages WHERE status = 'new' ORDER BY received_at").fetchall()
    summaries = []
    for message in messages:
        try:
            summaries.append(process_message(conn, message, brain))
            conn.commit()
        except Exception as error:  # noqa: BLE001  (any problem -> a human takes over)
            conn.rollback()  # undo the half-finished work for this message
            conn.execute("UPDATE messages SET status = 'manual_queue' WHERE message_id = ?",
                         (message["message_id"],))
            database.log_action(conn, "agent", "sent_to_manual_queue",
                                message_id=message["message_id"], details=repr(error))
            conn.commit()
            summaries.append({"message_id": message["message_id"], "intent": "ERROR",
                              "car": "-", "action": "manual_queue", "reply": repr(error)})
    return summaries


# ============================================================
# Run from the command line
# ============================================================

def main():
    sys.stdout.reconfigure(encoding="utf-8")  # show Arabic correctly in the terminal
    if not database.DB_FILE.exists():
        print("No database yet, building it first...")
        database.build_database().close()

    conn = database.get_connection()
    try:
        brain = get_brain()
    except RuntimeError as error:
        print(f"Cannot start: {error}")
        return
    summaries = process_new_messages(conn, brain=brain)
    if not summaries:
        print("No new messages. To start again: python src/database.py")
        return

    print(f"Processed {len(summaries)} messages "
          f"({'mock brain' if use_mock() else 'Claude API'}):\n")
    print(f"{'ID':<4} {'INTENT':<16} {'CAR':<20} {'ACTION':<13} DRAFT REPLY")
    for s in summaries:
        print(f"{s['message_id']:<4} {s['intent']:<16} {s['car']:<20} {s['action']:<13} "
              f"{s['reply'][:70]}...")
    conn.close()


if __name__ == "__main__":
    main()
