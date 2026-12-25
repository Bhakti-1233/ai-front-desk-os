# AI Front Desk OS — Step 7: n8n follow-up automation on outcome

Step 6 gave your graph an API. Step 7 closes the loop: every
**finished** outcome now triggers follow-up messages automatically.

```
Vapi call -> FastAPI /webhook/vapi -> LangGraph decides
          -> outcome (booked / nurture / approved / conflict)
          -> followup.py -> n8n webhook -> Switch by outcome
               booked    -> confirmation + reminder
               nurture   -> day-1 + day-3 follow-up
               approved  -> send the human-approved reply
               conflict  -> alternative-slot message
```

Paused leads (`paused_for_human_approval`) send **nothing** — the
follow-up fires only after you approve via `/approve`. And if n8n is
down, the customer reply still goes out; follow-up failure is logged,
never fatal. That separation is the interview point.

## Option A — No n8n yet (simulated, 2 minutes)

Works offline, no account. Follow-ups print in the server terminal
and appear in the API response under `"followup"`.

Terminal 1 (inside the folder where `main.py` is):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn api:app --port 8000
```

Terminal 2 (new PowerShell, same folder):

```powershell
.venv\Scripts\Activate.ps1
python test_client.py
```

Expected: health `step: 7`; Priya booked → followup `simulated`
with CONFIRMATION + REMINDER messages; Amit paused → followup
`skipped`; after approve → APPROVED REPLY simulated; Sara nurture →
DAY 1 + DAY 3 simulated. Server terminal shows `[followup:simulated]`
lines. Screenshot Terminal 2 output.

## Option B — Real n8n workflow

1. Open your n8n → **Workflows → Import from File** →
   `ai-front-desk-followup.n8n.json`.
2. Click **Activate** (top right). Demo sends are simulated inside
   n8n too — no credentials needed to test the routing.
3. Open node **1. Outcome webhook**, copy the **Production Webhook
   URL**. ⚠️ Never share or screenshot this URL — anyone with it can
   trigger your workflow.
4. In this folder, copy `.env.example` to `.env` and paste:
   `N8N_WEBHOOK_URL=<your production webhook URL>`
5. Restart the server (Ctrl+C in Terminal 1, then
   `python -m uvicorn api:app --port 8000`) and run
   `python test_client.py` again.

Expected: API responses show `"followup": "sent_to_n8n"` with
`http_status: 200`, server logs `[followup:n8n]`, and in n8n →
**Executions** you see each outcome routed by the Switch
(booked/nurture/approved/conflict) with `demo_sent` messages.

## Going real for a client (later, not today)

- Enable the disabled **WhatsApp** / **Gmail** nodes in the workflow
  and connect the client's credentials there. Use the official
  WhatsApp Business API — never unofficial automation on a client's
  number.
- Replace labelled demo waits with real **Wait nodes** (reminder
  1 day before; nurture day 1, then 2 more days) and check CRM
  status before each send — stop if the lead replied/booked/opted out.
- Add the customer's phone/email to the outcome payload (Vapi
  `call.customer.number`) so sends have a real destination.
- Keep `.env` out of GitHub. In production the webhook URL and any
  API tokens live in server secrets, never in code.

## Interview lines

- "The graph decides, n8n delivers — decision logic in LangGraph,
  messaging side-effects in n8n, joined by one outcome webhook."
- "Follow-up is fire-and-forget with failure isolation: n8n down
  never blocks the customer reply."
- "Nothing sends before human approval — paused outcomes are
  explicitly excluded from follow-up."
