# AI Front Desk OS — Step 6: FastAPI Webhook for Vapi

No Vapi account, no API key, no cost. The LangGraph brain from
Steps 1–5 is now reachable over HTTP. A finished Vapi call can
trigger it automatically — `test_client.py` pretends to be Vapi
so you can prove the whole flow on your own laptop first.

```
Vapi call ends
  -> POST /webhook/vapi   (end-of-call-report: transcript + caller)
  -> extract customer + what they said
  -> graph.invoke(thread_id = call id)
  -> outcome JSON: booked / awaiting_approval / nurture

Human approves a paused lead
  -> POST /approve {"thread_id": "...", "action": "approve"}
  -> same thread resumes (Step 5 checkpointing) -> CRM written
```

## Run it (Windows PowerShell — TWO terminals)

Download the zip, right-click → **Extract All**. Open the folder
where `main.py` is visible, click the address bar, type
`powershell`, press Enter.

**Terminal 1 — start the server, leave it running:**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn api:app --port 8000
```

Wait for `Application startup complete`. This terminal now looks
"stuck" — that is correct, the server is listening. Do not close it.

**Terminal 2 — open a second PowerShell in the same folder**
(address bar → `powershell` → Enter again), then:

```powershell
.venv\Scripts\Activate.ps1
python test_client.py
```

Screenshot the test client output. To stop the server afterwards,
go to Terminal 1 and press `Ctrl+C`.

## What you should see

| # | Test | Proof it worked |
|---|---|---|
| 0 | Health check | `{'status': 'ok', 'service': 'ai-front-desk-os', 'step': 6}` |
| 1 | Priya books (simple payload) | `status=completed outcome=appointment_booked booked_slot=2026-12-26 10:00` |
| 2 | Amit price question (real Vapi payload shape) | `status=awaiting_approval` + draft with **Rs 8,999** — not sent yet |
| 3 | Human approves Amit | `status=completed outcome=human_approved_reply_sent` |
| 4–5 | Karan pets → pause → human edits | `outcome=human_edited_reply_sent`, edited text sent |
| 6 | Sara browsing | `route=nurture outcome=nurture_followup` |

Afterwards open `data/crm_log.csv` in Excel — Priya, Amit, Karan
and Sara are all written with their outcomes. Paused leads only
reach the CRM after approval, same as Step 5.

## The 3 ideas (interview-ready)

1. **Webhook = event trigger.** Vapi doesn't wait for you to poll;
   when a call ends it POSTs an `end-of-call-report` to your URL.
   FastAPI receives it, LangGraph does the thinking. This is the
   same pattern as your n8n webhook nodes, in Python.
2. **Payload normalisation.** Real vendor payloads are nested and
   messy (`message.call.customer.name`, `artifact.messages`...).
   `extract_lead()` in `api.py` converts Vapi's shape — and a
   simple test shape — into one clean graph input. It takes only
   the **user's** transcript lines, so the AI's own words don't
   pollute lead qualification.
3. **thread_id = call id.** Each call becomes one checkpointed
   thread, so a paused approval can be resumed later through
   `POST /approve` with exactly that id. Stateless HTTP outside,
   stateful graph inside.

## Connecting real Vapi later (not needed today)

In Vapi, set the assistant's **Server URL** to
`https://your-domain/webhook/vapi` and enable the
`end-of-call-report` server message. Your laptop URL
(`127.0.0.1:8000`) is not reachable from the internet — production
needs a public HTTPS domain/tunnel, Vapi secret-header
verification, and idempotency (ignore duplicate webhook deliveries
for the same call id). Graph code stays unchanged.

## Next

Step 7: n8n follow-up automation — outcome from this API triggers
WhatsApp/email follow-ups automatically.
