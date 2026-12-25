"""
tools.py - Step 4: calendar booking + CRM write-back tools.

No API key, no cost. Local files act as the calendar and CRM so the
whole flow runs on your laptop:

  data/calendar_slots.json  = seed slots (the clinic's diary)
  data/calendar_state.json  = live bookings (created when you run)
  data/crm_log.csv          = every lead written back, one row each

Upgrade path (same interface, later step):
  LocalCalendar  -> Google Calendar API / GoHighLevel calendar API
  LocalCRM       -> GoHighLevel API (see GoHighLevelCRM stub below)
The graph does not change when you upgrade - only this file does.
"""
import csv
import json
import os
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")
SEED_PATH = os.path.join(DATA_DIR, "calendar_slots.json")
STATE_PATH = os.path.join(DATA_DIR, "calendar_state.json")
CRM_PATH = os.path.join(DATA_DIR, "crm_log.csv")

CRM_FIELDS = ["timestamp", "name", "service", "score", "route",
              "outcome", "booked_slot", "message"]


def reset_demo_data():
    """Start each demo run clean, so output is the same every time.
    (Production would NOT reset - bookings and CRM rows would persist.)"""
    os.makedirs(DATA_DIR, exist_ok=True)
    for path in (STATE_PATH, CRM_PATH):
        if os.path.exists(path):
            os.remove(path)


# ---------------------------------------------------------------- calendar
class LocalCalendar:
    """Booking tool: check availability, book a slot, prevent double-book."""

    def __init__(self):
        if os.path.exists(STATE_PATH):
            with open(STATE_PATH, encoding="utf-8") as f:
                self.slots = json.load(f)["slots"]
        else:
            with open(SEED_PATH, encoding="utf-8") as f:
                self.slots = json.load(f)["slots"]
            self._save()

    def _save(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(STATE_PATH, "w", encoding="utf-8") as f:
            json.dump({"slots": self.slots}, f, indent=2)

    def available_slots(self):
        return [s for s in self.slots if not s.get("booked_by")]

    def book(self, name, service, preferred_slot):
        """Try to book `preferred_slot` (e.g. '2026-12-26 10:00').
        Returns dict: status booked|conflict|not_found, slot, next_available.
        A taken slot is NEVER double-booked - caller offers the next one."""
        for slot in self.slots:
            if slot["slot"] == preferred_slot:
                if slot.get("booked_by"):
                    nxt = self.available_slots()
                    return {"status": "conflict", "slot": preferred_slot,
                            "next_available": nxt[0]["slot"] if nxt else None}
                slot["booked_by"] = name
                slot["service"] = service
                self._save()
                return {"status": "booked", "slot": preferred_slot,
                        "next_available": None}
        nxt = self.available_slots()
        return {"status": "not_found", "slot": preferred_slot,
                "next_available": nxt[0]["slot"] if nxt else None}


# --------------------------------------------------------------------- CRM
class LocalCRM:
    """CRM write-back tool: one row per lead in data/crm_log.csv.
    Open it in Excel after running - that file IS your CRM for now."""

    def write_lead(self, record):
        os.makedirs(DATA_DIR, exist_ok=True)
        row = {k: record.get(k, "") for k in CRM_FIELDS}
        row["timestamp"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        new_file = not os.path.exists(CRM_PATH)
        with open(CRM_PATH, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CRM_FIELDS)
            if new_file:
                writer.writeheader()
            writer.writerow(row)
        return {"status": "written", "crm": "local_csv", "path": CRM_PATH}


class GoHighLevelCRM:
    """Production upgrade stub - same write_lead() interface as LocalCRM.

    Later step: fill this with real API calls:
      POST /contacts/            (upsert contact: name, phone, tags)
      POST /opportunities/       (pipeline stage = route/outcome)
      POST /contacts/{id}/notes  (transcript + summary)
    Auth: Private Integration token from GoHighLevel settings,
    stored in .env as GHL_API_TOKEN, location id as GHL_LOCATION_ID.
    Never hard-code the token in this file.
    """

    def __init__(self):
        self.token = os.environ.get("GHL_API_TOKEN")
        self.location_id = os.environ.get("GHL_LOCATION_ID")

    def write_lead(self, record):
        raise NotImplementedError(
            "GoHighLevel write-back is a later step - LocalCRM is active. "
            "Set GHL_API_TOKEN + GHL_LOCATION_ID in .env when ready.")
