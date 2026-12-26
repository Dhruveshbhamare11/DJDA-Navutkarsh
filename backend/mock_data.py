"""Sample mock probabilities and helpers wired into Step 4 routing & security."""

from __future__ import annotations

from backend.routing import RED_WORDS, choose_lane, get_desk
from backend.security import mask_secrets

# Representative sample intents across all 8 desks for GET /intents in mock mode.
SAMPLE_INTENTS: list[dict[str, str]] = [
    {"intent": "lost_or_stolen_card", "desk": get_desk("lost_or_stolen_card")},
    {"intent": "compromised_card", "desk": get_desk("compromised_card")},
    {"intent": "topping_up_by_card", "desk": get_desk("topping_up_by_card")},
    {"intent": "transfer_not_received_by_recipient", "desk": get_desk("transfer_not_received_by_recipient")},
    {"intent": "declined_cash_withdrawal", "desk": get_desk("declined_cash_withdrawal")},
    {"intent": "exchange_rate", "desk": get_desk("exchange_rate")},
    {"intent": "request_refund", "desk": get_desk("request_refund")},
    {"intent": "verify_my_identity", "desk": get_desk("verify_my_identity")},
    {"intent": "card_arrival", "desk": get_desk("card_arrival")},
]

# Clearly labeled SAMPLE replay rows for GET /rushhour before rush_hour.csv arrives.
SAMPLE_RUSHHOUR: list[dict] = [
    {
        "message": "[SAMPLE] Someone used my card **** without permission",
        "true_desk": "Fraud and security",
        "baseline": {"desk": "Card payments and refunds", "points": 10.0},
        "ours": {"lane": "red", "desk": "Fraud and security", "points": 0.0},
    },
    {
        "message": "[SAMPLE] My transfer to Priya has not arrived since morning",
        "true_desk": "Transfers",
        "baseline": {"desk": "Transfers", "points": 0.0},
        "ours": {"lane": "auto", "desk": "Transfers", "points": 0.0},
    },
    {
        "message": "[SAMPLE] Top up failed or payment declined not sure",
        "true_desk": "Top-ups",
        "baseline": {"desk": "Card payments and refunds", "points": 3.0},
        "ours": {"lane": "question", "desk": "Top-ups", "points": 0.5},
    },
    {
        "message": "[SAMPLE] App keeps logging me out when I check PIN",
        "true_desk": "Account and identity",
        "baseline": {"desk": "Cards", "points": 3.0},
        "ours": {"lane": "human", "desk": "Account and identity", "points": 1.0},
    },
]

_QUESTION_LABELS: dict[str, str] = {
    "topping_up_by_card": "Adding money (top-up) failed",
    "declined_card_payment": "Card payment at a store failed",
}


def _mock_probabilities(masked_message: str) -> dict[str, float]:
    """Generate deterministic sample probabilities so all 4 lanes can be tested."""
    try:
        lower = masked_message.lower()
        # Trigger red lane when fraud/theft keywords appear.
        if any(w in lower for w in RED_WORDS):
            return {
                "lost_or_stolen_card": 0.72,
                "compromised_card": 0.18,
                "card_payment_not_recognised": 0.05,
            }
        # Trigger question lane with 2 close intents for ambiguous messages.
        if any(w in lower for w in ("unsure", "question", "maybe")):
            return {
                "topping_up_by_card": 0.44,
                "declined_card_payment": 0.39,
                "pending_top_up": 0.08,
            }
        # Trigger human lane when top probability is below 0.30.
        if any(w in lower for w in ("human", "agent", "help")):
            return {
                "verify_my_identity": 0.24,
                "passcode_forgotten": 0.21,
                "unable_to_verify_identity": 0.19,
            }
        # Default to high-confidence auto route for normal messages.
        return {
            "transfer_not_received_by_recipient": 0.91,
            "pending_transfer": 0.05,
            "transfer_timing": 0.02,
        }
    except Exception:
        return {"verify_my_identity": 0.20}


def _mock_reply(lane: str, desk: str) -> str:
    """Return a safe, caring sample reply without promising refunds or timelines."""
    if lane == "red":
        return (
            "[SAMPLE] We are treating this as urgent for your account safety. "
            "A security specialist is reviewing your message right now."
        )
    if lane == "question":
        return "[SAMPLE] Just to make sure we send this to the right team, which one fits best?"
    if lane == "human":
        return (
            "[SAMPLE] Thank you for reaching out. A support team member will review "
            "your message and assist you shortly."
        )
    return f"[SAMPLE] We have routed your message to our {desk} team so they can assist you."


def build_mock_route(message: str, auto_threshold: float | None = None) -> dict:
    """Mask secrets, score mock probabilities, and run the 5-step lane engine."""
    masked = mask_secrets(message)
    probs = _mock_probabilities(masked)
    threshold = 0.90 if auto_threshold is None else auto_threshold
    decision = choose_lane(masked, probs, qhat=0.65, auto_threshold=threshold)

    options = []
    if decision["lane"] == "question":
        options = [
            {
                "intent": intent_name,
                "label": _QUESTION_LABELS.get(intent_name, intent_name.replace("_", " ").title()),
            }
            for intent_name, _ in decision["shortlist"][:2]
        ]

    return {
        "lane": decision["lane"],
        "intent": decision["intent"],
        "desk": decision["desk"],
        "reply": _mock_reply(decision["lane"], decision["desk"]),
        "options": options,
        "helper_card": {
            "message": masked,
            "top3": [{"intent": name, "prob": round(prob, 4)} for name, prob in decision["top3"]],
            "shortlist_size": len(decision["shortlist"]),
            "desk_confidence": decision["desk_confidence"],
            "urgency": decision["urgency"],
            "reason": decision["reason"],
        },
    }


def build_mock_answer(message: str, intent: str) -> dict:
    """Mask message and return final auto-routed response for a chosen question intent."""
    masked = mask_secrets(message)
    desk = get_desk(intent)
    return {
        "lane": "auto",
        "intent": intent,
        "desk": desk,
        "reply": f"[SAMPLE] Thanks for confirming! We have routed your request to {desk}.",
        "options": [],
        "helper_card": {
            "message": masked,
            "top3": [{"intent": intent, "prob": 1.0}],
            "shortlist_size": 1,
            "desk_confidence": 1.0,
            "urgency": "high" if desk == "Fraud and security" else "normal",
            "reason": f"Customer confirmed intent '{intent}' via clarifying question.",
        },
    }
