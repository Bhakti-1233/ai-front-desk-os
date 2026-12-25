"""
AI Front Desk OS - Step 5: human-in-the-loop approval + checkpointing
(no API key, no cost)

Flow:  START -> qualify_lead -> rag_answer -> decide
              -> (book | human_review PAUSES for approval | nurture)
              -> crm_writeback -> END

New in Step 5:
- CHECKPOINTER (InMemorySaver): state auto-saves after every node,
  keyed by thread_id = one customer conversation (like a game save).
- human_review route calls interrupt(): graph PAUSES, draft reply is
  shown to a human, nothing is sent / written to CRM yet.
- Human resumes SAME thread with Command(resume=...):
    {"action": "approve"}                 -> send draft as-is
    {"action": "edit", "reply": "..."}    -> send human's edited reply
    {"action": "reject"}                  -> do not send draft
- MEMORY: same thread_id next turn remembers history + booked slot.
  A new thread_id starts fresh. That is checkpointing in action.

Production upgrade: InMemorySaver -> Postgres/SQLite checkpointer,
so paused approvals survive a server restart. Graph code unchanged.

Run:  python main.py
"""
from operator import add
from typing import Annotated, TypedDict, Literal
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
try:  # current name
    from langgraph.checkpoint.memory import InMemorySaver
except ImportError:  # older langgraph versions
    from langgraph.checkpoint.memory import MemorySaver as InMemorySaver

from rag import build_index, answer_from_chunks
from tools import LocalCalendar, LocalCRM, reset_demo_data

# Demo runs start clean so output matches the README every time.
reset_demo_data()
CALENDAR = LocalCalendar()
CRM = LocalCRM()

INDEX = build_index()
print(f"[rag] indexed {len(INDEX.chunks)} knowledge chunks")
print(f"[calendar] {len(CALENDAR.available_slots())} slots available")


class LeadState(TypedDict, total=False):
    name: str
    message: str
    preferred_slot: str     # e.g. "2026-12-26 10:00" (Step 4 input)
    service: str
    urgency: str
    score: int
    route: str
    reply: str
    knowledge_answer: str
    rag_confidence: float
    booking_status: str     # booked | conflict | not_found | "" (Step 4)
    booked_slot: str        # confirmed slot, if any (Step 4)
    outcome: str            # final CRM outcome label (Step 4)
    history: Annotated[list, add]  # every customer message, saved per
                            # thread by the checkpointer (Step 5)
    approval: str           # approve | edit | reject (Step 5)


SERVICES = ["cleaning", "consultation", "appointment", "quote",
            "support", "demo", "whitening", "implant", "braces",
            "aligners", "root canal", "kids"]
URGENT_WORDS = ["today", "urgent", "asap", "emergency", "now", "tomorrow"]
QUESTION_WORDS = ["how", "what", "when", "where", "price", "cost",
                  "charge", "open", "parking", "do you", "?"]


def qualify_lead(state: LeadState) -> LeadState:
    text = state["message"].lower()
    service = next((s for s in SERVICES if s in text), "general enquiry")
    urgency = "high" if any(w in text for w in URGENT_WORDS) else "medium"
    score = 40
    if service != "general enquiry":
        score += 30
    if urgency == "high":
        score += 20
    if len(text.split()) >= 8:
        score += 10
    return {"service": service, "urgency": urgency, "score": min(score, 100),
            "history": [f"{state['name']}: {state['message']}"]}


def rag_answer(state: LeadState) -> LeadState:
    text = state["message"].lower()
    is_question = any(w in text for w in QUESTION_WORDS)
    if not is_question:
        return {"knowledge_answer": "", "rag_confidence": 0.0}
    results = INDEX.retrieve(state["message"], top_k=2)
    answer, confidence = answer_from_chunks(state["message"], results)
    return {"knowledge_answer": answer or "", "rag_confidence": confidence}


def decide(state: LeadState) -> LeadState:
    text = state["message"].lower()
    is_question = any(w in text for w in QUESTION_WORDS)
    if is_question and not state.get("knowledge_answer"):
        return {"route": "human_review"}
    if state["score"] >= 90:
        route = "book"
    elif state["score"] >= 50:
        route = "human_review"
    else:
        route = "nurture"
    return {"route": route}


def route_after_decide(state: LeadState) -> Literal["book", "human_review", "nurture"]:
    return state["route"]  # type: ignore[return-value]


def _prefix(state: LeadState) -> str:
    ans = state.get("knowledge_answer", "")
    return (ans + " ") if ans else ""


def book(state: LeadState) -> LeadState:
    """Step 4: book route now calls the calendar TOOL for real."""
    preferred = state.get("preferred_slot", "")
    if not preferred:
        return {"booking_status": "", "booked_slot": "",
                "outcome": "awaiting_slot_choice",
                "reply": _prefix(state) +
                f"Great {state['name']}, I can book your {state['service']} "
                f"({state['urgency']} priority). What time suits you?"}
    result = CALENDAR.book(state["name"], state["service"], preferred)
    if result["status"] == "booked":
        return {"booking_status": "booked", "booked_slot": preferred,
                "outcome": "appointment_booked",
                "reply": _prefix(state) +
                f"Done {state['name']}! Your {state['service']} is booked "
                f"for {preferred}. We'll send a reminder before your visit."}
    # conflict or unknown slot: never double-book, offer next available
    nxt = result["next_available"]
    offer = (f"The next available slot is {nxt}. Shall I book that?"
             if nxt else "We're fully booked right now - a team member "
                         "will call you with options.")
    return {"booking_status": result["status"], "booked_slot": "",
            "outcome": "booking_conflict_offered_alternative",
            "reply": _prefix(state) +
            f"Sorry {state['name']}, {preferred} is just taken. {offer}"}


def human_review(state: LeadState) -> LeadState:
    """Step 5: draft a reply, then PAUSE for human approval.

    interrupt() saves the full state in the checkpointer and stops
    the graph. Nothing after this line runs until a human resumes
    the same thread_id with Command(resume=...). On resume this
    node re-runs from the top and interrupt() returns the human's
    decision instead of pausing again - so keep side effects
    (CRM writes, sends) AFTER the interrupt, never before it.
    """
    if state.get("knowledge_answer"):
        draft = (_prefix(state) +
                 f"Want me to book this for you, {state['name']}?")
    else:
        draft = (f"Thanks {state['name']}, I've noted your "
                 f"{state['service']} request and a team member "
                 f"will confirm shortly.")
    decision = interrupt({
        "type": "approval_needed",
        "customer": state["name"],
        "message": state["message"],
        "service": state.get("service", ""),
        "score": state.get("score", ""),
        "draft_reply": draft,
        "options": ["approve", "edit", "reject"],
    })
    # --- graph resumes here, possibly hours later, same thread ---
    if isinstance(decision, str):
        decision = {"action": decision}
    action = (decision or {}).get("action", "approve")
    if action == "edit":
        return {"approval": "edit", "outcome": "human_edited_reply_sent",
                "reply": decision.get("reply", draft)}
    if action == "reject":
        return {"approval": "reject", "outcome": "human_rejected_draft",
                "reply": f"Thanks {state['name']}, a team member will "
                         f"call you personally to help with this."}
    return {"approval": "approve",
            "outcome": "human_approved_reply_sent", "reply": draft}


def nurture(state: LeadState) -> LeadState:
    if state.get("knowledge_answer"):
        return {"outcome": "answered_nurture",
                "reply": _prefix(state) +
                "Let me know if you'd like to book a visit."}
    return {"outcome": "nurture_followup",
            "reply": f"Thanks {state['name']}, I'll send you details about "
                     f"our services and check in again soon."}


def crm_writeback(state: LeadState) -> LeadState:
    """Step 4: every lead, every route, written back to the CRM."""
    CRM.write_lead({
        "name": state["name"],
        "service": state.get("service", ""),
        "score": state.get("score", ""),
        "route": state.get("route", ""),
        "outcome": state.get("outcome", ""),
        "booked_slot": state.get("booked_slot", ""),
        "message": state.get("message", ""),
    })
    return {}


builder = StateGraph(LeadState)
builder.add_node("qualify_lead", qualify_lead)
builder.add_node("rag_answer", rag_answer)
builder.add_node("decide", decide)
builder.add_node("book", book)
builder.add_node("human_review", human_review)
builder.add_node("nurture", nurture)
builder.add_node("crm_writeback", crm_writeback)

builder.add_edge(START, "qualify_lead")
builder.add_edge("qualify_lead", "rag_answer")
builder.add_edge("rag_answer", "decide")
builder.add_conditional_edges("decide", route_after_decide)
builder.add_edge("book", "crm_writeback")
builder.add_edge("human_review", "crm_writeback")
builder.add_edge("nurture", "crm_writeback")
builder.add_edge("crm_writeback", END)

# Step 5: checkpointer = auto-save state after every node, per thread_id.
checkpointer = InMemorySaver()
graph = builder.compile(checkpointer=checkpointer)


def cfg(thread_id):
    """One thread_id = one customer conversation = one save file."""
    return {"configurable": {"thread_id": thread_id}}


if __name__ == "__main__":
    # ---- Part A: normal booking, no pause needed -------------------
    print("\n=== A. Priya books (no approval needed) ===")
    r = graph.invoke(
        {"name": "Priya",
         "message": "I need a cleaning appointment tomorrow, please book me in urgently",
         "preferred_slot": "2026-12-26 10:00"},
        cfg("priya-001"))
    print(f"  route={r['route']}  outcome={r['outcome']}  booked_slot={r['booked_slot']}")
    print(f"  reply: {r['reply']}")

    # ---- Part B: human_review PAUSES, human APPROVES ---------------
    print("\n=== B. Amit asks price -> PAUSE -> human approves ===")
    r = graph.invoke({"name": "Amit",
                      "message": "How much does teeth whitening cost?"},
                     cfg("amit-001"))
    pause = r["__interrupt__"][0].value
    print(f"  PAUSED. Draft waiting for approval: {pause['draft_reply'][:80]}...")
    saved = graph.get_state(cfg("amit-001"))
    print(f"  state saved in checkpointer: next node = {saved.next}, "
          f"customer = {saved.values['name']}, score = {saved.values['score']}")
    print("  (nothing sent, nothing in CRM yet - graph is frozen)")
    r = graph.invoke(Command(resume={"action": "approve"}), cfg("amit-001"))
    print(f"  RESUMED same thread. approval={r['approval']}  outcome={r['outcome']}")
    print(f"  reply sent: {r['reply'][:100]}...")

    # ---- Part C: human EDITS the draft -----------------------------
    print("\n=== C. Karan asks about pets -> PAUSE -> human edits ===")
    r = graph.invoke({"name": "Karan", "message": "Do you treat pets also?"},
                     cfg("karan-001"))
    print(f"  PAUSED. Draft: {r['__interrupt__'][0].value['draft_reply']}")
    r = graph.invoke(Command(resume={
        "action": "edit",
        "reply": "Hi Karan, we only treat humans here! For pets, "
                 "PawsCare Vet on MG Road is great. Anything for "
                 "your own teeth we can help with?"}), cfg("karan-001"))
    print(f"  RESUMED. approval={r['approval']}  outcome={r['outcome']}")
    print(f"  reply sent: {r['reply']}")

    # ---- Part D: human REJECTS the draft ---------------------------
    print("\n=== D. Rohan -> PAUSE -> human rejects draft ===")
    r = graph.invoke({"name": "Rohan",
                      "message": "Can I get a quote for implant treatment?"},
                     cfg("rohan-001"))
    print(f"  PAUSED. Draft: {r['__interrupt__'][0].value['draft_reply'][:80]}...")
    r = graph.invoke(Command(resume={"action": "reject"}), cfg("rohan-001"))
    print(f"  RESUMED. approval={r['approval']}  outcome={r['outcome']}")
    print(f"  reply sent instead: {r['reply']}")

    # ---- Part E: MEMORY - same thread vs new thread ----------------
    print("\n=== E. Memory: same thread_id remembers, new one does not ===")
    r = graph.invoke({"name": "Priya",
                      "message": "thanks, see you then"},
                     cfg("priya-001"))   # SAME thread as Part A
    print(f"  Priya turn 2 (same thread priya-001): "
          f"history turns={len(r['history'])}, "
          f"remembered booked_slot={r.get('booked_slot')}")
    r2 = graph.invoke({"name": "Priya",
                       "message": "thanks, see you then"},
                      cfg("priya-NEW"))  # NEW thread = fresh customer
    print(f"  Priya turn 1 (new thread priya-NEW):  "
          f"history turns={len(r2['history'])}, "
          f"remembered booked_slot={r2.get('booked_slot') or '(none - fresh start)'}")

    print("\n[crm] every finished lead written to data/crm_log.csv")
    print("Step 5 done. Step 6: run the FastAPI webhook - see README-STEP-6.md")
