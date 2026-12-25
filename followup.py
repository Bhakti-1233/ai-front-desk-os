"""
AI Front Desk OS - Step 7: follow-up automation on outcome

After the graph finishes (booked / nurture / human approved / conflict),
api.py calls send_followup(outcome). Two modes:

1. N8N_WEBHOOK_URL set in .env  -> POST outcome JSON to your n8n
   workflow (ai-front-desk-followup.n8n.json), which switches by
   outcome and sends confirmation / reminder / follow-up messages.
2. Not set (default)            -> SIMULATED: prints what n8n would
   send. No account, no cost, works offline.

Golden rules:
- Follow-up failure must NEVER break the main reply. If n8n is down,
  we log it and return {"followup": "failed", ...} - the customer
  still gets their answer.
- The webhook URL is a secret-ish link. Keep it in .env only.
  Never commit it, never screenshot it, never send it to anyone.

.env format (same folder as this file):
  N8N_WEBHOOK_URL=https://your-n8n.example/webhook/ai-front-desk-followup
"""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

# Outcomes worth a follow-up message. Paused leads
# (paused_for_human_approval) are NOT sent - nothing is approved yet.
FOLLOWUP_OUTCOMES = {
    "appointment_booked",
    "booking_conflict_offered_alternative",
    "nurture_followup",
    "answered_nurture",
    "human_approved_reply_sent",
    "human_edited_reply_sent",
    "human_rejected_draft",
    "awaiting_slot_choice",
}


def load_env() -> dict:
    """Tiny .env reader (no extra install). Real env vars win."""
    env = {}
    path = Path(__file__).with_name(".env")
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                env[key.strip()] = value.strip().strip('"').strip("'")
    env.update({k: v for k, v in os.environ.items() if k in env or k == "N8N_WEBHOOK_URL"})
    return env


def simulated_messages(outcome: dict) -> list:
    """What the n8n workflow would send, per outcome. Keep in sync
    with the Code nodes in ai-front-desk-followup.n8n.json."""
    name = outcome.get("name") or "there"
    service = outcome.get("service") or "appointment"
    slot = outcome.get("booked_slot") or ""
    reply = outcome.get("reply") or ""
    kind = outcome.get("outcome", "")
    if kind == "appointment_booked":
        return [
            f"CONFIRMATION -> {name}: Hi {name}, your {service} is confirmed for {slot}. Reply to reschedule.",
            f"REMINDER (1 day before) -> {name}: Reminder: your {service} is tomorrow ({slot}). See you soon!",
        ]
    if kind == "booking_conflict_offered_alternative":
        return [f"ALTERNATIVE SLOT -> {name}: {reply}"]
    if kind in ("nurture_followup", "answered_nurture"):
        return [
            f"FOLLOW-UP DAY 1 -> {name}: Hi {name}, thanks for enquiring about {service}. Want me to book a visit?",
            f"FOLLOW-UP DAY 3 -> {name}: Hi {name}, still happy to help with {service} whenever you're ready. Reply STOP to opt out.",
        ]
    if kind in ("human_approved_reply_sent", "human_edited_reply_sent", "human_rejected_draft"):
        return [f"APPROVED REPLY -> {name}: {reply}"]
    if kind == "awaiting_slot_choice":
        return [f"SLOT CHOICE -> {name}: {reply}"]
    return []


def send_followup(outcome: dict) -> dict:
    """Send one finished outcome to n8n, or simulate. Never raises."""
    kind = outcome.get("outcome", "")
    if outcome.get("status") != "completed" or kind not in FOLLOWUP_OUTCOMES:
        return {"followup": "skipped", "reason": f"outcome {kind!r} needs no follow-up yet"}

    url = load_env().get("N8N_WEBHOOK_URL", "").strip()
    if not url:
        messages = simulated_messages(outcome)
        for msg in messages:
            print(f"[followup:simulated] {msg}")
        return {"followup": "simulated", "messages": messages,
                "hint": "set N8N_WEBHOOK_URL in .env to send via n8n"}

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(outcome).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = resp.read().decode("utf-8", "replace")[:500]
            print(f"[followup:n8n] outcome={kind} -> HTTP {resp.status}")
            return {"followup": "sent_to_n8n", "http_status": resp.status,
                    "n8n_response": body}
    except Exception as exc:  # n8n down must not break the customer reply
        print(f"[followup:failed] n8n unreachable ({exc}); customer reply unaffected")
        return {"followup": "failed", "error": str(exc),
                "messages": simulated_messages(outcome)}
