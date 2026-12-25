"""
Step 6 test client - pretends to be Vapi. No account, no API key.

Start the server first (Terminal 1):
  python -m uvicorn api:app --port 8000
Then run this (Terminal 2):
  python test_client.py

Uses only Python's standard library (urllib) - nothing extra to install.
"""
import json
import urllib.request

BASE = "http://127.0.0.1:8000"


def call(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        BASE + path, data=data, method=method,
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode())


def show(title, result):
    print(f"\n=== {title} ===")
    for key in ("status", "thread_id", "name", "service", "score",
                "route", "outcome", "booked_slot"):
        if result.get(key) not in ("", None):
            print(f"  {key}={result[key]}")
    text = result.get("reply") or result.get("draft_reply") or ""
    if text:
        label = "draft (not sent yet)" if result["status"] == "awaiting_approval" else "reply"
        print(f"  {label}: {text[:110]}")


if __name__ == "__main__":
    print("Checking server...")
    print(" ", call("GET", "/health"))

    # 1) Simple payload -> books straight away, no pause
    show("1. Priya books (simple payload)", call("POST", "/webhook/vapi", {
        "name": "Priya",
        "message": "I need a cleaning appointment tomorrow, please book me in urgently",
        "preferred_slot": "2026-12-26 10:00",
        "thread_id": "priya-call-001",
    }))

    # 2) Real Vapi end-of-call-report shape -> PAUSES for approval
    paused = call("POST", "/webhook/vapi", {
        "message": {
            "type": "end-of-call-report",
            "transcript": "AI: Hello, GlowCare Dental. "
                          "User: How much does teeth whitening cost?",
            "summary": "Caller asked the price of teeth whitening.",
            "call": {"id": "amit-call-001",
                     "customer": {"name": "Amit", "number": "+910000000000"}},
            "artifact": {"messages": [
                {"role": "assistant", "message": "Hello, GlowCare Dental."},
                {"role": "user", "message": "How much does teeth whitening cost?"},
            ]},
        }
    })
    show("2. Amit price question (Vapi payload) -> PAUSED", paused)

    # 3) Human approves -> same thread resumes, reply sent, CRM written
    show("3. Human approves Amit", call("POST", "/approve", {
        "thread_id": paused["thread_id"], "action": "approve",
    }))

    # 4) Unknown question -> PAUSES -> human edits the reply
    paused = call("POST", "/webhook/vapi", {
        "name": "Karan", "message": "Do you treat pets also?",
        "thread_id": "karan-call-001",
    })
    show("4. Karan pets -> PAUSED", paused)
    show("5. Human edits Karan's reply", call("POST", "/approve", {
        "thread_id": paused["thread_id"], "action": "edit",
        "reply": "Hi Karan, we only treat humans here! For pets, "
                 "PawsCare Vet on MG Road is great.",
    }))

    # 6) Just browsing -> nurture follow-up, no pause
    show("6. Sara browsing -> nurture", call("POST", "/webhook/vapi", {
        "name": "Sara", "message": "hi just looking around",
        "thread_id": "sara-call-001",
    }))

    print("\n[crm] finished leads written to data/crm_log.csv")
    print("Step 7 done. Next: dashboard (Step 8).")
