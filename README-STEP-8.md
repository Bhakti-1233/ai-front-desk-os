# AI Front Desk OS — Step 8: Streamlit dashboard

Steps 1–7 built the brain, the API, and the follow-ups. Step 8 is
what the **business owner** sees: one page with every lead, booking,
and outcome — read live from the files your tools already write.

```
data/crm_log.csv          (Step 4 CRM write-back)
data/calendar_state.json  (Step 4 calendar bookings)
        |
        v
dashboard.py (Streamlit)  ->  http://localhost:8501
```

## Run it (PowerShell, inside the folder where `main.py` is)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run dashboard.py
```

Your browser opens **http://localhost:8501** automatically.
The terminal looks busy/stuck — that is correct, the dashboard
server is running. Press **Ctrl+C** in that terminal to stop it.

> Port note: Streamlit uses port **8501**; your FastAPI server from
> Steps 6–7 uses **8000**. They can run at the same time in two
> terminals — run `python test_client.py`, then hit
> **🔄 Refresh data** on the dashboard and watch new leads appear.

## What you should see

- **5 metrics:** Total leads, Booked, Human approved, Nurture,
  Avg lead score.
- **Outcomes chart** (appointment_booked, human_approved_reply_sent,
  nurture_followup, …) and **Routes chart** (book / human_review /
  nurture).
- **📅 Calendar:** booked slots with customer + service, and the
  slots still available.
- **Leads table** with Route / Outcome dropdown filters and a
  search box (try searching `whitening`).

First run in a fresh folder: demo data is seeded automatically
(6 leads — Priya booked 2026-12-26 10:00, Amit approved, Karan
edited, Rohan rejected, Vikram conflict, Sara nurture), so metrics
read **6 total / 1 booked / 2 human approved / 1 nurture /
avg score 66.7**. A blue banner tells you it is demo data.

To see **real** data: run `python main.py`, or start the Step 7
server and run `python test_client.py` in a second terminal, then
Refresh. (Each demo run resets `crm_log.csv` first — that is
`reset_demo_data()` in tools.py, so output stays predictable.
Production would keep history forever.)

Screenshot the dashboard for your portfolio — this page plus the
architecture image is the CV proof.

## Going real for a client (later, not today)

- Point `load_leads()` at GoHighLevel / Postgres instead of CSV —
  the metrics and charts do not change, only the loader.
- Add login (Streamlit secrets / reverse-proxy auth) before any
  client data is on a public URL. Never expose lead data openly.
- Deploy beside the FastAPI app (Step 9 Docker) so one
  `docker compose up` runs brain + API + dashboard.

## Interview lines

- "The dashboard reads the same CRM write-back the graph produces —
  no separate reporting pipeline to drift out of sync."
- "Data loading is plain stdlib CSV/JSON functions, unit-testable
  without Streamlit; the UI is a thin layer on top."
- "Demo seeding means the dashboard is never blank in a client
  walkthrough, and it never overwrites real leads."
