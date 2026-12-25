# AI Front Desk OS

A voice-first AI front desk for a small business (demo: GlowCare Dental).
A customer enquiry — from a Vapi voice call or any webhook — is qualified,
answered from the business knowledge base, routed to booking / human
approval / nurture, written back to the CRM, followed up automatically,
and shown on an owner dashboard.

Built end-to-end with **LangGraph** (agent brain), **FastAPI** (webhook API),
**n8n** (follow-up automation), and **Streamlit** (dashboard).
Runs locally with **no API key and no cost** in demo mode.

## Architecture

```
Customer call / enquiry
        |
        v
Vapi end-of-call-report  ──POST──>  FastAPI  /webhook/vapi      (api.py)
                                        |
                                        v
                              LangGraph brain                    (main.py)
                              qualify_lead -> rag_answer -> decide
                                        |
                    ┌───────────────────┼───────────────────┐
                    v                   v                   v
                  book           human_review            nurture
             (calendar tool,   (interrupt(): PAUSE,   (follow-up
              no double-book)   human approve/        sequence)
                                edit/reject)
                    └───────────────────┼───────────────────┘
                                        v
                              crm_writeback  (tools.py)
                                        |
              ┌─────────────────────────┼─────────────────────────┐
              v                         v                         v
      follow-up automation      owner dashboard          CRM log
      (followup.py -> n8n       (dashboard.py,           (data/crm_log.csv)
       workflow JSON)            Streamlit :8501)
```

State is checkpointed per customer (`thread_id` = call id), so a paused
approval can resume hours later on the same thread, and a returning
customer's history and booked slot are remembered.

## Features

- **Lead qualification** — service detection, urgency, 0–100 score, routing.
- **RAG answers** — questions answered from `knowledge/clinic_knowledge.txt`
  (hours, prices, parking…) with a confidence threshold: below it, the
  system does **not guess** — it routes to a human.
- **Calendar booking tool** — checks availability, books, never
  double-books; a conflict offers the next available slot.
- **Human-in-the-loop** — sensitive/uncertain replies pause via LangGraph
  `interrupt()`; a human approves, edits, or rejects via `POST /approve`.
  Nothing is sent or written to CRM while paused.
- **Checkpointing memory** — same `thread_id` remembers history + booking;
  a new thread starts fresh.
- **CRM write-back** — every finished lead, every route, one row each.
- **Follow-up automation** — confirmation + reminder for bookings,
  day-1/day-3 nurture, approved-reply send; simulated by default, or
  POSTed to the included n8n workflow.
- **Owner dashboard** — total/booked/human-approved/nurture metrics,
  avg lead score, outcome & route charts, calendar slots, filterable
  leads table. Demo data seeds automatically so it is never blank.
- **Docker** — one `docker compose up` runs API + dashboard with a
  shared data volume and healthchecks.

## Tech stack

| Layer | Tech |
|---|---|
| Agent brain | Python, LangGraph (StateGraph, conditional edges, interrupt, InMemorySaver checkpointer) |
| Knowledge / RAG | Pure-Python TF-IDF retrieval over chunked business docs (starter — see Honest scope) |
| API | FastAPI + Uvicorn (`/health`, `/webhook/vapi`, `/approve`) |
| Voice entry | Vapi end-of-call-report payload normalisation (user-turn transcript extraction) |
| Tools | Local calendar + CRM behind interfaces ready for GoHighLevel / Google Calendar |
| Follow-ups | n8n workflow (`ai-front-desk-followup.n8n.json`) + Python connector |
| Dashboard | Streamlit |
| Packaging | Docker + Docker Compose |

## Run it — Docker (easiest)

```bash
docker compose up --build
```

- API health: http://localhost:8000/health
- Dashboard: http://localhost:8501
- Stop: Ctrl+C, then `docker compose down`
  (`docker compose down -v` also deletes the shared data volume.)

Both services share the `frontdesk-data` volume at `/app/data`, so leads
written by the API appear on the dashboard after Refresh.

> Note: each API start resets demo bookings/CRM (`reset_demo_data()`)
> so demo output is predictable. Production would remove that reset.

## Run it — local Python (Windows PowerShell)

Inside the folder where `main.py` is:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py                      # graph demo: book / pause / memory
```

API + test client (two terminals):

```powershell
# Terminal 1 (leave running)
python -m uvicorn api:app --port 8000
# Terminal 2
python test_client.py
```

Dashboard:

```powershell
python -m streamlit run dashboard.py   # http://localhost:8501
```

macOS/Linux: use `source .venv/bin/activate` instead of the Activate.ps1 line.

## Demo flow (what to show)

1. `python main.py` — Priya books; Amit's price question **pauses** for
   approval (draft shown, nothing sent); Karan edited; Rohan rejected;
   Priya's same thread remembers her slot, a new thread does not.
2. API + `python test_client.py` — a Vapi-style payload in, outcome JSON
   out; paused lead approved via `/approve`; follow-up messages fire
   (confirmation/reminder, approved reply, day-1/day-3 nurture).
3. Dashboard — metrics, charts, booked slot, leads table; Refresh after
   the test client and watch real leads replace seed data.
4. Optional real n8n: import `ai-front-desk-followup.n8n.json`, Activate,
   copy the Production Webhook URL into `.env` as `N8N_WEBHOOK_URL`
   (see `.env.example`; never share/commit `.env`), restart, re-run.

Expected headline numbers on seed data: **6 total leads / 1 booked /
2 human approved / 1 nurture / avg score 66.7**.

## Honest scope (what is real vs starter)

This is a working end-to-end system with deliberate starter
implementations behind production-shaped interfaces:

- **RAG is TF-IDF, not embeddings + LLM.** Retrieval is real (chunk →
  index → top-k → confidence threshold → grounded extractive answer),
  but the upgrade path is embeddings + Chroma/pgvector + LLM generation
  behind the same `retrieve()` interface. No API key needed today.
- **Qualification is rule-based** (keywords/score), not an LLM classifier.
  The graph structure is where an LLM node would slot in.
- **Calendar/CRM are local files** (`data/calendar_state.json`,
  `data/crm_log.csv`) behind `LocalCalendar` / `LocalCRM` interfaces;
  `GoHighLevelCRM` stub documents the real API calls. The graph does
  not change when these are swapped.
- **Checkpointer is in-memory** (`InMemorySaver`); production uses
  Postgres/SQLite so paused approvals survive restarts.
- **Follow-ups are simulated by default** (printed/logged). The included
  n8n workflow routes by outcome with simulated-send nodes and disabled
  WhatsApp/Gmail nodes for the real version; real sends need the
  official WhatsApp Business API and customer phone/email in the payload.
- **Vapi is payload-compatible, not connected live** — `test_client.py`
  pretends to be Vapi. Going live needs a public HTTPS URL, webhook
  secret verification, and idempotency on call id.
- **No auth** on API/dashboard — add login/reverse-proxy auth before any
  real client data is exposed.

## Project structure

```
main.py                              LangGraph brain (qualify/RAG/decide/book/approve/nurture/CRM)
rag.py                               TF-IDF knowledge retrieval + confidence threshold
tools.py                             LocalCalendar, LocalCRM, GoHighLevelCRM stub
api.py                               FastAPI: /health, /webhook/vapi, /approve
followup.py                          outcome -> simulated messages or n8n webhook POST
dashboard.py                         Streamlit owner dashboard
test_client.py                       pretends to be Vapi, exercises the API
ai-front-desk-followup.n8n.json      importable n8n follow-up workflow
knowledge/clinic_knowledge.txt       business knowledge base (demo clinic)
data/calendar_slots.json             seed diary slots
Dockerfile / docker-compose.yml      API :8000 + dashboard :8501, shared volume
CV-BULLETS-AND-INTERVIEW.md          CV bullets, portfolio text, talking points
DEMO-VIDEO-SCRIPT.md                 90-second demo recording script
README-STEP-6/7/8.md                 build-step notes (API / n8n / dashboard)
```

## Security notes

- No secrets in this repo. `.env` (n8n webhook URL, future GHL token)
  is git/docker-ignored — never commit, share, or screenshot it.
- Never send the n8n workflow file or webhook URL to prospects as proof;
  demo video/dashboard screenshots only.
