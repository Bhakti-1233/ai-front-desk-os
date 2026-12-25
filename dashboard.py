"""
dashboard.py - Step 8: Streamlit dashboard for AI Front Desk OS.

The business owner's view of everything Steps 1-7 did:

  data/crm_log.csv          -> every lead the graph finished
                               (written by tools.LocalCRM, Step 4)
  data/calendar_state.json  -> live bookings
                               (written by tools.LocalCalendar, Step 4)

Run it (inside the folder where main.py is):

    python -m streamlit run dashboard.py

Opens http://localhost:8501 in your browser. Ctrl+C stops it.

No API key, no cost. If crm_log.csv does not exist yet (you have not
run main.py / test_client.py in this folder), demo rows are seeded so
the dashboard is never empty - run the real flow and refresh, and
your real leads replace the seed on the next reset_demo_data() run.

Data-loading functions below use only the standard library, so they
can be unit-tested without Streamlit:  python -c "import dashboard"
"""
import csv
import json
import os
from collections import Counter
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")
CRM_PATH = os.path.join(DATA_DIR, "crm_log.csv")
STATE_PATH = os.path.join(DATA_DIR, "calendar_state.json")
SEED_SLOTS_PATH = os.path.join(DATA_DIR, "calendar_slots.json")

CRM_FIELDS = ["timestamp", "name", "service", "score", "route",
              "outcome", "booked_slot", "message"]

# Demo rows mirror the Step 5/6/7 test cases, so numbers match what
# you already saw in the terminal. Only used when no real CRM exists.
DEMO_LEADS = [
    {"name": "Priya", "service": "cleaning", "score": "90",
     "route": "book", "outcome": "appointment_booked",
     "booked_slot": "2026-12-26 10:00",
     "message": "I need teeth cleaning urgently, please book me tomorrow"},
    {"name": "Amit", "service": "whitening", "score": "70",
     "route": "human_review", "outcome": "human_approved_reply_sent",
     "booked_slot": "",
     "message": "How much does teeth whitening cost?"},
    {"name": "Karan", "service": "general enquiry", "score": "40",
     "route": "human_review", "outcome": "human_edited_reply_sent",
     "booked_slot": "",
     "message": "Do you treat pets also?"},
    {"name": "Rohan", "service": "implant", "score": "70",
     "route": "human_review", "outcome": "human_rejected_draft",
     "booked_slot": "",
     "message": "What is the price of a dental implant?"},
    {"name": "Vikram", "service": "cleaning", "score": "90",
     "route": "book", "outcome": "booking_conflict_offered_alternative",
     "booked_slot": "",
     "message": "Book my cleaning tomorrow at 10 please"},
    {"name": "Sara", "service": "general enquiry", "score": "40",
     "route": "nurture", "outcome": "nurture_followup",
     "booked_slot": "",
     "message": "hi just looking around"},
]


# ------------------------------------------------------------- data loading
def seed_demo_data():
    """Create demo crm_log.csv + calendar_state.json if missing.

    Never overwrites real data. Returns True if anything was seeded.
    """
    os.makedirs(DATA_DIR, exist_ok=True)
    seeded = False
    if not os.path.exists(CRM_PATH) or os.path.getsize(CRM_PATH) == 0:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with open(CRM_PATH, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CRM_FIELDS)
            writer.writeheader()
            for lead in DEMO_LEADS:
                writer.writerow({"timestamp": now, **lead})
        seeded = True
    if not os.path.exists(STATE_PATH) and os.path.exists(SEED_SLOTS_PATH):
        with open(SEED_SLOTS_PATH, encoding="utf-8") as f:
            slots = json.load(f)["slots"]
        for slot in slots:  # Priya owns the first slot in the demo story
            if slot["slot"] == "2026-12-26 10:00":
                slot["booked_by"] = "Priya"
                slot["service"] = "cleaning"
        with open(STATE_PATH, "w", encoding="utf-8") as f:
            json.dump({"slots": slots}, f, indent=2)
        seeded = True
    return seeded


def load_leads(path=CRM_PATH):
    """All CRM rows as dicts, score converted to int where possible."""
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        try:
            row["score"] = int(float(row.get("score") or 0))
        except (TypeError, ValueError):
            row["score"] = 0
    return rows


def load_slots():
    """Calendar slots: live state if present, else the seed diary."""
    for path in (STATE_PATH, SEED_SLOTS_PATH):
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return json.load(f).get("slots", [])
    return []


def compute_metrics(leads):
    """The five headline numbers, from CRM rows only."""
    outcomes = [lead.get("outcome", "") for lead in leads]
    scores = [lead["score"] for lead in leads
              if isinstance(lead.get("score"), (int, float))]
    return {
        "total_leads": len(leads),
        "booked": outcomes.count("appointment_booked"),
        "human_approved": sum(
            1 for o in outcomes
            if o in ("human_approved_reply_sent",
                     "human_edited_reply_sent")),
        "nurture": sum(1 for o in outcomes if "nurture" in o),
        "avg_score": round(sum(scores) / len(scores), 1) if scores else 0,
    }


def count_by(leads, field):
    """{value: count} for charts, most common first."""
    return dict(Counter(lead.get(field) or "(blank)"
                          for lead in leads).most_common())


# ------------------------------------------------------------------- the UI
def main():
    import streamlit as st

    st.set_page_config(page_title="AI Front Desk OS",
                       page_icon="🦷", layout="wide")
    seeded = seed_demo_data()
    leads = load_leads()
    slots = load_slots()
    metrics = compute_metrics(leads)

    st.title("🦷 AI Front Desk OS — GlowCare Dental")
    st.caption("Every lead the LangGraph brain finished, "
               "read live from data/crm_log.csv")
    if seeded:
        st.info("Demo data seeded — no real crm_log.csv yet. Run "
                "`python main.py` or the Step 7 server + "
                "`python test_client.py`, then Refresh.")
    if st.button("🔄 Refresh data"):
        st.rerun()

    # Headline metrics
    cols = st.columns(5)
    cols[0].metric("Total leads", metrics["total_leads"])
    cols[1].metric("Booked 📅", metrics["booked"])
    cols[2].metric("Human approved ✅", metrics["human_approved"])
    cols[3].metric("Nurture 🌱", metrics["nurture"])
    cols[4].metric("Avg lead score", metrics["avg_score"])

    # Charts: where leads ended up, and which route they took
    left, right = st.columns(2)
    with left:
        st.subheader("Outcomes")
        st.bar_chart(count_by(leads, "outcome"))
    with right:
        st.subheader("Routes")
        st.bar_chart(count_by(leads, "route"))

    # Booked slots from the calendar tool's live state
    st.subheader("📅 Calendar")
    booked = [s for s in slots if s.get("booked_by")]
    available = [s for s in slots if not s.get("booked_by")]
    cal_left, cal_right = st.columns(2)
    with cal_left:
        st.write(f"**Booked ({len(booked)})**")
        for s in booked:
            st.write(f"- {s['slot']} — {s['booked_by']}"
                     f" ({s.get('service') or 'general'})")
        if not booked:
            st.write("No bookings yet.")
    with cal_right:
        st.write(f"**Available ({len(available)})**")
        for s in available:
            st.write(f"- {s['slot']}")

    # Leads table with filters
    st.subheader("Leads")
    f1, f2, f3 = st.columns(3)
    routes = ["All routes"] + sorted({l.get("route", "") for l in leads})
    outcomes = ["All outcomes"] + sorted(
        {l.get("outcome", "") for l in leads})
    route_pick = f1.selectbox("Route", routes)
    outcome_pick = f2.selectbox("Outcome", outcomes)
    search = f3.text_input("Search name / service / message")

    shown = leads
    if route_pick != "All routes":
        shown = [l for l in shown if l.get("route") == route_pick]
    if outcome_pick != "All outcomes":
        shown = [l for l in shown if l.get("outcome") == outcome_pick]
    if search:
        needle = search.lower()
        shown = [l for l in shown if needle in " ".join(
            str(l.get(k, "")) for k in ("name", "service", "message")
        ).lower()]

    st.caption(f"Showing {len(shown)} of {len(leads)} leads")
    st.dataframe(
        [{k: lead.get(k, "") for k in CRM_FIELDS} for lead in shown],
        use_container_width=True, hide_index=True)

    st.caption("Step 8 done. Next: Docker + README + demo video "
               "for the CV (Step 9).")


if __name__ == "__main__":
    main()
