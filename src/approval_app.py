"""
Approval screen (roadmap step 6b, UC-09 Approve / Edit Reply)

A simple web page where staff approve, edit or reject the agent's draft replies.
All rules live in approval.py; this file only shows them on screen.

Run from the project folder (with .venv active):
    streamlit run src/approval_app.py
Then open http://localhost:8501 in your browser.
"""

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))  # find our own files in src/

import agent      # noqa: E402
import approval   # noqa: E402
import database   # noqa: E402
from approval import ApprovalError  # noqa: E402

INTENT_LABELS = {
    "sales_inquiry": "💬 Sales inquiry",
    "test_drive": "🚗 Test drive",
    "service_booking": "🔧 Service booking",
    "complaint": "⚠️ Complaint",
    "other": "❓ Other",
}

st.set_page_config(page_title="CarService Agent – Approvals", page_icon="🚗", layout="wide")

# Arabic and English on one page: each paragraph chooses its own direction (right-to-left for Arabic)
st.markdown("<style>textarea, .stMarkdown p, .stAlert p {unicode-bidi: plaintext;}</style>",
            unsafe_allow_html=True)


def flash(kind, text):
    """Remember a message to show after the page reloads."""
    st.session_state["flash"] = (kind, text)


def build_demo_data():
    """Fresh database with the 30 sample messages, processed by the agent."""
    conn = database.build_database()
    agent.process_new_messages(conn)
    conn.close()


# ============================================================
# Sidebar: who am I + demo tools
# ============================================================

st.sidebar.title("🚗 CarService Agent")
role = st.sidebar.radio("I am the…", list(approval.ROLES), format_func=approval.ROLES.get)
st.sidebar.caption("Demo only: no login yet. In a real system each staff member signs in.")

if not database.DB_FILE.exists():
    st.title("Approval queue")
    st.info("There is no database yet. Create the demo data to start.")
    if st.button("Create demo data", type="primary"):
        build_demo_data()
        st.rerun()
    st.stop()

conn = database.get_connection()

st.sidebar.divider()
st.sidebar.subheader("Demo tools")
new_count = conn.execute("SELECT COUNT(*) FROM messages WHERE status = 'new'").fetchone()[0]
if st.sidebar.button(f"▶ Run agent on {new_count} new messages", disabled=new_count == 0):
    agent.process_new_messages(conn)
    flash("success", f"The agent drafted replies for {new_count} messages.")
    st.rerun()
if st.sidebar.button("↺ Reset demo data"):
    conn.close()
    build_demo_data()
    flash("info", "Demo data reset: 30 fresh messages, drafted by the agent.")
    st.rerun()

# ============================================================
# Main page: the approval queue
# ============================================================

if "flash" in st.session_state:
    kind, text = st.session_state.pop("flash")
    getattr(st, kind)(text)

expired = approval.expire_old_holds(conn)  # UC-05 flow 6b
if expired:
    st.warning(f"{expired} held slot(s) were not approved within 2 hours and were released.")

st.title(f"Approval queue — {approval.ROLES[role]}")
items = approval.pending_messages(conn, role)

col1, col2, col3 = st.columns(3)
col1.metric("Waiting for you", len(items))
col2.metric("High priority", sum(1 for r in items if r["priority"] == "high"))
col3.metric("Slots on hold", sum(1 for r in items if r["booking_status"] == "held"))

if not items:
    st.success("Nothing is waiting for you. 🎉")

for row in items:
    message_id = row["message_id"]
    with st.container(border=True):
        left, right = st.columns([2, 3])

        with left:
            priority = "  🔴 **HIGH PRIORITY**" if row["priority"] == "high" else ""
            st.markdown(f"**{message_id}** · {INTENT_LABELS[row['intent']]}{priority}")
            st.caption(f"{row['channel']} · received {row['received_at']}")
            who = " · ".join(x for x in (row["name"], row["phone"]) if x) or "unknown customer"
            st.markdown(f"👤 {who}")
            st.info(row["text"])
            if row["booking_status"] == "held":
                when = agent.slot_text({"date": row["slot_date"], "start_time": row["slot_time"]}, "en")
                st.markdown(f"📅 **Slot on hold:** {when}  \n"
                            f"Released at {row['held_until'][11:16]} if not approved.")
            elif row["booking_status"] == "expired":
                st.error("The 2-hour hold expired and the slot was released. Reject this draft.")

        with right:
            text_key = f"reply_{message_id}"
            st.text_area("Draft reply (you can edit it before approving)",
                         value=row["draft_reply"], key=text_key, height=150)
            reason = st.text_input("Reason (only if you reject)", key=f"reason_{message_id}")
            approve_col, reject_col = st.columns(2)

            if approve_col.button("✅ Approve & send", key=f"approve_{message_id}", type="primary"):
                try:
                    # edit() saves as 'edited' if the text changed, otherwise as 'approved'
                    approval.edit(conn, message_id, role, st.session_state[text_key])
                    status = conn.execute("SELECT reply_status FROM messages WHERE message_id = ?",
                                          (message_id,)).fetchone()[0]
                    flash("success", f"{message_id} {status} and sent (simulated).")
                except ApprovalError as error:
                    flash("error", str(error))
                st.rerun()

            if reject_col.button("❌ Reject", key=f"reject_{message_id}"):
                try:
                    approval.reject(conn, message_id, role, reason)
                    flash("warning", f"{message_id} rejected. Nothing was sent; any held slot is free again.")
                except ApprovalError as error:
                    flash("error", str(error))
                st.rerun()

# ============================================================
# History
# ============================================================

st.divider()
st.subheader("Recent decisions (all staff)")
history = approval.recent_decisions(conn)
if history:
    st.dataframe([dict(r) for r in history], hide_index=True)
else:
    st.caption("No decisions yet.")

conn.close()
