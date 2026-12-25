"""
AI Front Desk OS - Step 7: FastAPI webhook + n8n follow-up on outcome
(Step 6 API unchanged, plus followup.py - see README-STEP-7.md)

Now the LangGraph brain from Steps 1-5 is reachable over HTTP:

  Vapi call ends
      -> Vapi POSTs an "end-of-call-report" to /webhook/vapi
      -> we extract customer + what they said (transcript)
      -> graph.invoke(...) with thread_id = call id
      -> outcome JSON back: booked / awaiting_approval / nurture ...

  Human approves a paused lead
      -> POST /approve {"thread_id": "...", "action": "approve"}
      -> graph resumes the SAME thread (Step 5 checkpointing)

Endpoints:
  GET  /health         -> {"status": "ok", ...}
  POST /webhook/vapi   -> Vapi end-of-call-report OR simple test payload
  POST /approve        -> resume a paused human_review lead

Simple test payload (what test_client.py also uses):
  {"name": "Priya", "message": "I need a cleaning appointment...",
   "preferred_slot": "2026-12-26 10:00", "thread_id": "priya-001"}

Run (Terminal 1, leave it running):
  python -m uvicorn api:app --port 8000
Then in Terminal 2:
  python test_client.py
"""
import re

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from langgraph.types import Command

# Importing main builds + compiles the graph (Steps 1-5 unchanged).
from main import graph, cfg
from followup import send_followup

app = FastAPI(title="AI Front Desk OS", version="final-step-9")


def _first(*values):
    """First non-empty value, else ''."""
    for v in values:
        if v:
            return v
    return ""


def extract_lead(payload: dict) -> dict:
    """Normalise Vapi end-of-call-report AND simple payloads into
    the graph's input: name / message / preferred_slot / thread_id.

    Vapi shape (simplified):
      {"message": {"type": "end-of-call-report",
                   "transcript": "AI: ... User: ...",
                   "summary": "...",
                   "call": {"id": "call-123",
                            "customer": {"name": "Amit",
                                         "number": "+91..."}},
                   "artifact": {"transcript": "...",
                                "messages": [{"role": "user",
                                              "message": "..."}]},
                   "analysis": {"summary": "...",
                                "structuredData": {...}}}}
    """
    inner = payload.get("message") if isinstance(payload.get("message"), dict) else {}
    call = inner.get("call") or payload.get("call") or {}
    customer = call.get("customer") or inner.get("customer") or payload.get("customer") or {}
    artifact = inner.get("artifact") or payload.get("artifact") or {}
    analysis = inner.get("analysis") or payload.get("analysis") or {}
    structured = analysis.get("structuredData") or {}

    # What did the customer actually say? Prefer user turns only,
    # so the AI's own words don't pollute lead qualification.
    message = ""
    msgs = artifact.get("messages") or []
    user_lines = [m.get("message", "") for m in msgs
                  if isinstance(m, dict) and m.get("role") == "user"]
    if user_lines:
        message = " ".join(user_lines).strip()
    if not message:
        message = _first(
            payload.get("message") if isinstance(payload.get("message"), str) else "",
            payload.get("transcript"),
            inner.get("transcript"),
            artifact.get("transcript"),
            analysis.get("summary"),
            inner.get("summary"),
            payload.get("summary"),
        )

    name = _first(payload.get("name"), payload.get("customer_name"),
                  customer.get("name"), structured.get("name"), "Caller")
    preferred_slot = _first(payload.get("preferred_slot"),
                            structured.get("preferred_slot"),
                            structured.get("appointment_time"),
                            structured.get("slot"))
    thread_id = _first(payload.get("thread_id"), call.get("id"),
                       inner.get("callId"),
                       re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + "-call")
    return {"name": name, "message": message,
            "preferred_slot": preferred_slot, "thread_id": thread_id}


def outcome_json(thread_id: str, result: dict) -> dict:
    """One clean JSON shape whether the graph finished or paused."""
    interrupts = result.get("__interrupt__") or []
    if interrupts:
        pause = interrupts[0].value
        return {
            "status": "awaiting_approval",
            "thread_id": thread_id,
            "name": pause.get("customer", ""),
            "service": pause.get("service", ""),
            "score": pause.get("score", ""),
            "route": "human_review",
            "outcome": "paused_for_human_approval",
            "draft_reply": pause.get("draft_reply", ""),
            "options": pause.get("options", ["approve", "edit", "reject"]),
            "next_step": "POST /approve with this thread_id + action",
        }
    return {
        "status": "completed",
        "thread_id": thread_id,
        "name": result.get("name", ""),
        "service": result.get("service", ""),
        "score": result.get("score", ""),
        "route": result.get("route", ""),
        "outcome": result.get("outcome", ""),
        "booked_slot": result.get("booked_slot", ""),
        "reply": result.get("reply", ""),
        "rag_confidence": result.get("rag_confidence", 0.0),
    }


def with_followup(outcome: dict) -> dict:
    """Step 7: fire n8n follow-up (or simulated print) for finished
    outcomes. send_followup never raises, so n8n being down can
    never break the customer reply."""
    outcome["followup"] = send_followup(outcome)
    return outcome


@app.get("/health")
def health():
    return {"status": "ok", "service": "ai-front-desk-os", "step": 9}


@app.post("/webhook/vapi")
async def vapi_webhook(request: Request):
    payload = await request.json()
    lead = extract_lead(payload)
    if not lead["message"]:
        return JSONResponse(status_code=422, content={
            "error": "no transcript/message found in payload",
            "hint": "send {name, message} or a Vapi end-of-call-report"})
    state = {"name": lead["name"], "message": lead["message"]}
    if lead["preferred_slot"]:
        state["preferred_slot"] = lead["preferred_slot"]
    result = graph.invoke(state, cfg(lead["thread_id"]))
    return with_followup(outcome_json(lead["thread_id"], result))


@app.post("/approve")
async def approve(request: Request):
    """Resume a lead paused at human_review (Step 5 interrupt).

    Body: {"thread_id": "amit-001", "action": "approve"}
          {"thread_id": "...", "action": "edit", "reply": "..."}
          {"thread_id": "...", "action": "reject"}
    """
    body = await request.json()
    thread_id = body.get("thread_id", "")
    action = body.get("action", "approve")
    if not thread_id or action not in ("approve", "edit", "reject"):
        return JSONResponse(status_code=422, content={
            "error": "send thread_id and action approve|edit|reject"})
    saved = graph.get_state(cfg(thread_id))
    if not saved.next:
        return JSONResponse(status_code=409, content={
            "error": f"thread {thread_id} is not paused (nothing to approve)"})
    decision = {"action": action}
    if action == "edit":
        decision["reply"] = body.get("reply", "")
    result = graph.invoke(Command(resume=decision), cfg(thread_id))
    return with_followup(outcome_json(thread_id, result))
