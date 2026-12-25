# AI Front Desk OS — CV bullets, portfolio text, interview points

Honest framing: this is a self-built end-to-end project (demo clinic data),
built Dec 2026. Say "built" — do not claim a live client deployment,
production LangGraph traffic, or LLM/embeddings RAG. The strength is the
architecture and the working system, stated accurately.

## CV project entry (copy-paste)

**AI Front Desk OS — LangGraph voice-agent system** (Python, LangGraph,
FastAPI, n8n, Streamlit, Docker)

- Built an end-to-end AI front desk: Vapi voice-call webhook → LangGraph
  agent (lead qualification, knowledge-base RAG, conditional routing) →
  calendar booking / human approval / nurture → CRM write-back →
  automated follow-ups → owner dashboard.
- Implemented human-in-the-loop approvals with LangGraph `interrupt()` +
  checkpointing: uncertain replies pause with a draft, nothing is sent
  until a human approves/edits/rejects, and the same `thread_id` resumes
  with full conversation memory.
- RAG over business documents with a confidence threshold — below
  threshold the agent routes to a human instead of guessing
  (starter TF-IDF retrieval behind an embeddings-ready interface).
- Booking tool with availability checks and double-book prevention
  (conflict offers next slot); every lead written back to CRM with
  route/outcome/score.
- FastAPI webhook normalising Vapi end-of-call-report payloads
  (user-turn transcript extraction, thread_id = call id) plus an
  `/approve` resume endpoint; n8n workflow for confirmation/reminder
  and day-1/day-3 follow-ups routed by outcome.
- Streamlit owner dashboard (metrics, outcome/route charts, calendar,
  filterable leads) and Docker Compose packaging (API + dashboard,
  shared data volume, healthchecks) — one command to run.

Short version (2 bullets, if space is tight):

- Built AI Front Desk OS: LangGraph agent behind a FastAPI Vapi webhook —
  qualifies leads, answers from a knowledge base with a no-guess
  confidence threshold, books appointments, pauses for human approval
  via interrupt/checkpointing, writes back to CRM.
- Added n8n outcome-based follow-ups, a Streamlit owner dashboard, and
  Docker Compose packaging; local calendar/CRM sit behind interfaces
  ready for GoHighLevel.

## Portfolio description (copy-paste)

**AI Front Desk OS**
An AI receptionist system for small businesses, built with LangGraph.
A voice call (Vapi) hits a FastAPI webhook; the LangGraph brain
qualifies the lead, answers questions from the business knowledge base,
and routes each enquiry to booking, human approval, or nurture.
Uncertain cases pause for a human to approve, edit, or reject the draft
reply — checkpointed per customer, so approvals resume with full
memory. Bookings check availability and never double-book, every lead
is written back to the CRM, follow-ups fire automatically through n8n,
and the owner watches it all on a Streamlit dashboard. Packaged with
Docker Compose. Demo data: a dental clinic; the same graph adapts to
real estate, clinics, and home services by swapping the knowledge base
and tools.

One-liner: "LangGraph AI front desk — voice webhook in, booked
appointment / human-approved reply / nurture follow-up out, CRM and
dashboard updated automatically."

## Interview talking points

1. **Why LangGraph over a plain chain/agent loop?** The flow is a state
   machine with branches and a pause point. State = typed data packet,
   nodes = steps, conditional edges = routing, compile = activate.
   Checkpointing and interrupt are built into the runtime — exactly
   what human approval needs.
2. **Human-in-the-loop design.** `interrupt()` freezes the graph with
   the draft; side effects (CRM write, sends) live *after* the interrupt
   because the node re-runs on resume. Approve/edit/reject via API,
   same thread_id. In production: Postgres checkpointer so pauses
   survive restarts, approval UI in Slack/dashboard.
3. **No-guess RAG.** Retrieval returns a confidence; below 0.25 the
   answer is suppressed and the lead routes to human_review. Example:
   "Do you treat pets?" → human, not a hallucinated answer. Honest
   scope: TF-IDF starter; upgrade is embeddings + vector store + LLM
   generation behind the same interface, then evals on real questions.
4. **Tool design.** Calendar and CRM are tools behind interfaces
   (`book()`, `write_lead()`); local files today, GoHighLevel/Google
   Calendar tomorrow, graph unchanged. Double-book prevention and
   conflict-offers-next-slot are in the tool, not the prompt.
5. **Webhook engineering.** Vapi payload normalisation: prefer user-turn
   transcript lines so the AI's own words don't pollute qualification;
   thread_id = call id gives memory + idempotency key. Production adds
   secret verification and a public HTTPS endpoint.
6. **Follow-ups decoupled.** Outcome JSON → n8n Switch by outcome
   (booked/nurture/approved/conflict). If n8n is down, the connector
   logs and returns — the customer reply is never blocked by follow-up
   failure. Paused leads send nothing.
7. **Dashboard reads the same CRM write-back** the graph produces — no
   separate reporting pipeline to drift. Data loaders are stdlib and
   unit-testable; Streamlit is a thin UI layer.
8. **What I'd do next / production gaps** (say these before they ask):
   LLM qualification + embeddings RAG with evals, Postgres
   checkpointer, real GHL/Calendar APIs, official WhatsApp Business API
   sends with template rules, auth on API/dashboard, remove demo reset,
   tests + CI. Knowing the gap list is the senior signal.
9. **Connection to production experience:** shipped voice agents and
   n8n/GoHighLevel automations for US clients through an agency
   (Vapi/Retell, CRM write-back, follow-ups) — this project rebuilds
   that pattern as a LangGraph system I own end-to-end.

## Numbers you can quote (from the demo, labelled as demo)

- 6 demo leads routed: 1 booked, 2 human-approved/edited, 1 rejected
  draft, 1 booking conflict handled, 1 nurture; avg lead score 66.7.
- 11 knowledge chunks indexed; price/hours/parking questions answered
  grounded in the knowledge file; out-of-scope question routed to human.
- 3 API endpoints, 5 follow-up branches in n8n, 2 Docker services.
