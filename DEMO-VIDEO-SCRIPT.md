# AI Front Desk OS — 90-second demo video script

Record screen + voice (or captions). Keep terminal font big, dashboard
ready in browser. **Never show `.env`, webhook URLs, or API keys.**
Have ready before recording: Terminal 1 (API), Terminal 2 (test client),
browser tab on http://localhost:8501, architecture image/README open.

Total target: ~90 seconds. Speak the lines, show the action.

---

**[0:00–0:10] Hook — show architecture image / README diagram**
> "This is AI Front Desk OS — an AI receptionist I built with LangGraph.
> A voice call comes in, and the system qualifies, answers, books, or
> asks a human — then updates the CRM and dashboard automatically."

**[0:10–0:30] The brain — run `python main.py`, point at Parts A + B**
> "The LangGraph brain: qualify, answer from the knowledge base, decide.
> Priya books instantly. Amit asks a price — the graph *pauses* with a
> draft reply. Nothing is sent until a human approves. That's
> human-in-the-loop with checkpointing."

Show: `PAUSED. Draft waiting for approval` → `RESUMED same thread.
approval=approve`.

**[0:30–0:45] No-guess + memory — point at Parts C + E**
> "Out-of-scope questions don't get guessed answers — Karan asks about
> pets, a human edits the reply. And the same customer thread remembers
> Priya's booked slot; a new thread starts fresh."

**[0:45–1:05] Real API — Terminal 1 server logs + Terminal 2 test client**
> "It's a real API. A Vapi end-of-call payload hits the FastAPI webhook,
> outcome JSON comes back, approvals resume via the API — and follow-ups
> fire automatically: booking confirmation and reminder, approved
> replies, day-one and day-three nurture, routed through n8n."

Show: `POST /webhook/vapi 200 OK`, `[followup:simulated] CONFIRMATION`,
`FOLLOW-UP DAY 1 / DAY 3` lines. (Say "simulated sends in demo mode" —
honesty reads as senior.)

**[1:05–1:20] Dashboard — browser, refresh, scroll metrics → leads table**
> "The owner sees everything: leads, bookings, human approvals, average
> score, calendar slots, and every lead with its route and outcome —
> read live from the same CRM write-back."

**[1:20–1:30] Close — show `docker compose up` line / README**
> "Packaged with Docker Compose — API and dashboard, one command.
> Local calendar and CRM sit behind interfaces ready for GoHighLevel,
> so this pattern drops into real client systems. That's AI Front Desk OS."

---

## Recording checklist

- [ ] Fresh run first so output matches the script (demo resets each run)
- [ ] Terminal font large; dashboard zoomed; notifications off
- [ ] No `.env`, webhook URL, tokens, or personal files on screen
- [ ] Say "demo clinic data" once — never imply a live client
- [ ] Export 1080p; thumbnail = dashboard metrics or architecture image
- [ ] Caption/title: "AI Front Desk OS — LangGraph + FastAPI + n8n + Streamlit"
