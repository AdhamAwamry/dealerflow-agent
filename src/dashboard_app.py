"""
KPI dashboard for the Branch Manager (roadmap step 9, UC-12 View KPI Dashboard, FR-09)

All numbers come from kpis.py; this file only shows them.

Run from the project folder (with .venv active):
    streamlit run src/dashboard_app.py
Then open the address Streamlit prints (http://localhost:8501 if no other app runs).
"""

import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

import database  # noqa: E402
import kpis      # noqa: E402

st.set_page_config(page_title="CarService Agent – Dashboard", page_icon="📊", layout="wide")

LABELS = {
    "sales_inquiry": "Sales inquiry", "test_drive": "Test drive",
    "service_booking": "Service booking", "complaint": "Complaint", "other": "Other",
    "pending_approval": "Waiting for approval", "approved": "Approved", "edited": "Edited",
    "rejected": "Rejected", "manual_queue": "Manual queue",
    "free": "Free", "held": "Held", "booked": "Booked",
}

# ---------------- colours (validated palette, light + dark) ----------------
# Checked with the data-viz palette validator: colour-blind safe on both themes.
# Light mode: the 3rd colour is below 3:1 contrast, so every chart has a data table.
THEMES = {
    "light": {"series": ["#2a78d6", "#eb6834", "#1baf7a"], "surface": "#ffffff",
              "ink": "#52514e", "muted": "#898781", "grid": "#e1e0d9", "axis": "#c3c2b7"},
    "dark": {"series": ["#3987e5", "#d95926", "#199e70"], "surface": "#0e1117",
             "ink": "#c3c2b7", "muted": "#898781", "grid": "#2c2c2a", "axis": "#383835"},
}
theme_type = getattr(getattr(st.context, "theme", None), "type", None) or "light"
COLORS = THEMES["dark" if theme_type == "dark" else "light"]


def style(chart, height):
    """Quiet axes and grid so the data stands out."""
    return (chart.properties(height=height, background="transparent")
            .configure_view(stroke=None)
            .configure_axis(labelColor=COLORS["ink"], titleColor=COLORS["muted"],
                            gridColor=COLORS["grid"], domainColor=COLORS["axis"],
                            tickColor=COLORS["axis"], labelFont="system-ui", titleFont="system-ui",
                            labelFontSize=12, titleFontSize=12, titleFontWeight="normal")
            .configure_legend(labelColor=COLORS["ink"], titleColor=COLORS["muted"],
                              labelFont="system-ui", titleFont="system-ui", orient="top"))


def bar_chart(rows, label_field, value_field, value_title):
    """Horizontal bars, one colour (comparing amounts), biggest first, hover tooltip."""
    data = pd.DataFrame(rows)
    chart = alt.Chart(data).mark_bar(cornerRadiusEnd=4, size=18, color=COLORS["series"][0]).encode(
        x=alt.X(f"{value_field}:Q", title=value_title, axis=alt.Axis(tickMinStep=1)),
        y=alt.Y(f"{label_field}:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220)),
        tooltip=[alt.Tooltip(f"{label_field}:N", title=" "), alt.Tooltip(f"{value_field}:Q", title=value_title)],
    )
    return style(chart, height=40 * len(data) + 30), data


def show_table(data, label="Show data"):
    with st.expander(label):
        st.dataframe(data, hide_index=True)


def percent(value):
    return "–" if value is None else f"{value * 100:.0f}%"


# ============================================================
# Page
# ============================================================

st.title("📊 Branch Manager dashboard")
st.caption("CarService Agent · demo data (30 fake customer messages) · "
           "staff decisions are made on the approval page")

if not database.DB_FILE.exists():
    st.info("No database yet. Run `python src/database.py` and `python src/agent.py` first.")
    st.stop()

if st.button("↻ Refresh"):
    st.rerun()

conn = database.get_connection()
messages = kpis.message_overview(conn)
replies = kpis.reply_overview(conn)
leads = kpis.lead_overview(conn)
double = kpis.double_bookings(conn)
bookings = kpis.booking_overview(conn)
speed = kpis.decision_times(conn)
accuracy = kpis.intent_accuracy()

# ---------------- KPI scorecard (business analysis, section 7) ----------------

st.subheader("KPI scorecard")
st.caption("Targets from the business analysis. ✅ met · ❌ not met · ⏳ in progress")
c1, c2, c3, c4, c5 = st.columns(5)

c1.metric("Replies sent", f"{replies['answered']} / {replies['handled']}",
          help="Approved or edited replies, out of all handled messages.")
lost_status = "✅" if replies["not_answered"] == 0 else "⏳"
c1.caption(f"{lost_status} Not answered yet: {replies['not_answered']} · target: close to 0")

c2.metric("Leads saved", percent(leads["saved_rate"]),
          help="Real requests (not greetings / spam) saved as a lead.")
c2.caption(f"{'✅' if leads['saved_rate'] == 1 else '❌'} {leads['saved']} of {leads['requests']} "
           "requests · target: 100%")

c3.metric("Double-bookings", double, help="Slots with more than one active booking.")
c3.caption(f"{'✅' if double == 0 else '❌'} Blocked by the database · target: 0")

c4.metric("Intent accuracy", percent(accuracy["accuracy"]),
          help="Step 8 test: 40 unseen messages, mock brain (rule-based).")
c4.caption(f"{'✅' if accuracy['accuracy'] > accuracy['target'] else '❌'} "
           f"{accuracy['correct']}/{accuracy['total']} unseen messages · target: > 90%")

if speed["average_minutes"] is None:
    c5.metric("Draft → decision", "–", help="No staff decisions yet.")
    c5.caption("⏳ No decisions yet · target: < 5 min")
else:
    c5.metric("Draft → decision", f"{speed['average_minutes']:.1f} min",
              help="Average minutes from the agent's draft to the staff decision (real clock). "
                   "Demo messages have invented 'received' times, so received → reply is not measured.")
    c5.caption(f"{'✅' if speed['average_minutes'] < 5 else '❌'} {speed['decisions']} decisions · "
               "target: < 5 min")

st.divider()

# ---------------- volume ----------------

v1, v2, v3, v4 = st.columns(4)
v1.metric("Messages", messages["total"])
v2.metric("High-priority complaints", leads["high_priority"])
v3.metric("Bookings confirmed", bookings["confirmed"])
v4.metric("Slots on hold", bookings["held"])

left, right = st.columns(2)

with left:
    st.markdown("**Messages by intent**")
    rows = [{"Intent": LABELS[r["label"]], "Messages": r["messages"]} for r in kpis.count_by(conn, "intent")]
    chart, data = bar_chart(rows, "Intent", "Messages", "Messages")
    st.altair_chart(chart, use_container_width=True)
    show_table(data)

with right:
    st.markdown("**Reply status** — where every message stands")
    rows = [{"Status": LABELS[s], "Messages": n} for s, n in replies["counts"].items()]
    chart, data = bar_chart(rows, "Status", "Messages", "Messages")
    st.altair_chart(chart, use_container_width=True)
    show_table(data)

# ---------------- slots ----------------

st.markdown("**Slots for the next 14 days** — test drive and service (closed on Fridays)")
slot_rows = kpis.slots_per_day(conn)
slots = pd.DataFrame(slot_rows)
slots["Day"] = pd.to_datetime(slots["date"]).dt.strftime("%a %d %b")
slots["Status"] = slots["status"].map(LABELS)
order = ["Booked", "Held", "Free"]
slot_chart = alt.Chart(slots).mark_bar(size=22, stroke=COLORS["surface"], strokeWidth=2).encode(
    x=alt.X("Day:N", sort=list(dict.fromkeys(slots["Day"])), title=None, axis=alt.Axis(labelAngle=0)),
    y=alt.Y("sum(slots):Q", title="Slots"),
    color=alt.Color("Status:N", scale=alt.Scale(domain=order, range=COLORS["series"]),
                    legend=alt.Legend(title=None)),
    order=alt.Order("status_order:Q"),
    tooltip=[alt.Tooltip("Day:N"), alt.Tooltip("Status:N"), alt.Tooltip("sum(slots):Q", title="Slots")],
).transform_calculate(status_order="indexof(['Booked','Held','Free'], datum.Status)")
st.altair_chart(style(slot_chart, height=260), use_container_width=True)
show_table(slots.pivot_table(index="Day", columns="Status", values="slots", aggfunc="sum", fill_value=0,
                             sort=False).reset_index()[["Day"] + [c for c in order if c in slots["Status"].unique()]])

# ---------------- accuracy + channels ----------------

left, right = st.columns(2)

with left:
    st.markdown("**Intent accuracy per intent** — step 8 test set, mock brain")
    rows = [{"Intent": LABELS[i], "Recognised": hit / total if total else 0, "Messages": f"{hit}/{total}"}
            for i, (hit, total) in accuracy["recall"].items()]
    data = pd.DataFrame(rows)
    bars = alt.Chart(data).mark_bar(cornerRadiusEnd=4, size=18, color=COLORS["series"][0]).encode(
        x=alt.X("Recognised:Q", title="Recognised", scale=alt.Scale(domain=[0, 1]),
                axis=alt.Axis(format="%")),
        y=alt.Y("Intent:N", sort="-x", title=None),
        tooltip=[alt.Tooltip("Intent:N"), alt.Tooltip("Recognised:Q", format=".0%"),
                 alt.Tooltip("Messages:N")],
    )
    target = alt.Chart(pd.DataFrame({"x": [accuracy["target"]]})).mark_rule(
        strokeDash=[4, 4], color=COLORS["ink"]).encode(x="x:Q")
    target_label = alt.Chart(pd.DataFrame({"x": [accuracy["target"]], "text": ["target 90%"]})).mark_text(
        align="left", dx=4, dy=-6, color=COLORS["ink"], fontSize=11).encode(
        x="x:Q", y=alt.value(0), text="text:N")
    st.altair_chart(style(bars + target + target_label, height=230), use_container_width=True)
    show_table(data.assign(Recognised=data["Recognised"].map(lambda v: f"{v:.0%}")))
    st.caption("Keyword rules miss words they don't know. Full report: docs/accuracy-report.md")

with right:
    st.markdown("**Messages by channel**")
    rows = [{"Channel": r["label"].capitalize(), "Messages": r["messages"]} for r in kpis.count_by(conn, "channel")]
    chart, data = bar_chart(rows, "Channel", "Messages", "Messages")
    st.altair_chart(chart, use_container_width=True)
    show_table(data)

# ---------------- complaints ----------------

st.markdown("**⚠️ Complaints (high priority, FR-06)**")
complaint_rows = kpis.complaints(conn)
if complaint_rows:
    table = pd.DataFrame(complaint_rows).rename(columns={
        "message_id": "ID", "received_at": "Received", "name": "Customer", "phone": "Phone",
        "text": "Message", "reply_status": "Reply"})
    table["Reply"] = table["Reply"].map(lambda s: LABELS.get(s, s))
    table = table.fillna("–")  # unknown name / phone
    st.markdown("<style>[data-testid='stDataFrame'] {unicode-bidi: plaintext;}</style>", unsafe_allow_html=True)
    st.dataframe(table, hide_index=True)
else:
    st.caption("No complaints.")

conn.close()
