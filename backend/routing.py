"""Desk mapping and 5-step lane decision engine from PROJECT.md (Step 4)."""

from __future__ import annotations

from collections import defaultdict

# Ordered desk rules: first matching keyword list wins.
DESK_RULES: list[tuple[tuple[str, ...], str]] = [
    (("lost_or_stolen", "compromised", "not_recognised", "swallowed"), "Fraud and security"),
    (("top_up", "topping"), "Top-ups"),
    (("transfer", "beneficiary", "receiving_money"), "Transfers"),
    (("cash", "atm"), "Cash and ATM"),
    (("exchange", "fiat"), "Currency exchange"),
    (("refund", "charge", "payment", "direct_debit", "transaction"), "Card payments and refunds"),
    (
        ("identity", "verify", "passcode", "pin", "personal", "terminate", "age_limit", "country", "phone"),
        "Account and identity",
    ),
]

DEFAULT_DESK = "Cards"

RED_WORDS: tuple[str, ...] = (
    "stolen",
    "stole",
    "steal",
    "robbed",
    "fraud",
    "hacked",
    "scam",
    "someone used",
    "didn't make",
    "didnt make",
    "did not make",
    "never made",
    "i didn't authorise",
    "i didn't authorize",
    "didn't authorise",
    "didn't authorize",
    "didnt authorise",
    "didnt authorize",
    "without my permission",
    "card is missing",
    "lost my card",
    "lost my phone",
    "someone withdrew",
    "money was taken",
    "unauthorised",
    "unauthorized",
    "chori",
    "chura liya",
    "dhokha",
    "fraud ho gaya",
    "card kho gaya",
    "phone kho gaya",
    "kho gaya",
    "paise kat gaye without",
)


def has_red_word(text: str) -> bool:
    """Normalize curly apostrophes, strip negations, and check English/Hinglish red phrases."""
    lower_msg = text.lower().replace("\u2019", "'").replace("\u2018", "'").replace("\u02bc", "'")
    for neg in ("no fraud", "not fraud", "not a scam", "not hacked", "not stolen"):
        lower_msg = lower_msg.replace(neg, "")
    return any(word in lower_msg for word in RED_WORDS)


def get_desk(intent_name: str) -> str:
    """Map a BANKING77 intent name to one of the 8 support desks."""
    lower = intent_name.lower()
    # Check rules in strict priority order; first matching keyword wins.
    for keywords, desk in DESK_RULES:
        if any(kw in lower for kw in keywords):
            return desk
    return DEFAULT_DESK


def compute_desk_probabilities(intent_probs: dict[str, float]) -> dict[str, float]:
    """Sum intent probabilities per desk."""
    totals: dict[str, float] = defaultdict(float)
    # Group all 77 intent probabilities into their 8 desk buckets.
    for intent, prob in intent_probs.items():
        totals[get_desk(intent)] += prob
    return dict(totals)


def build_shortlist(intent_probs: dict[str, float], qhat: float = 0.65) -> list[tuple[str, float]]:
    """Return intents with probability >= (1 - qhat), sorted highest first."""
    # Conformal cutoff: keep only plausible candidates above (1 - qhat).
    cutoff = max(0.0, 1.0 - qhat)
    selected = [(intent, prob) for intent, prob in intent_probs.items() if prob >= cutoff]
    selected.sort(key=lambda item: item[1], reverse=True)
    return selected


def choose_lane(
    masked_message: str,
    intent_probs: dict[str, float],
    qhat: float = 0.65,
    auto_threshold: float = 0.90,
    cutoffs: dict | None = None,
) -> dict:
    """Apply the 5-step lane rules in exact PROJECT.md order and return routing metadata."""
    try:
        if not intent_probs:
            return {
                "lane": "human",
                "intent": "unknown",
                "desk": DEFAULT_DESK,
                "top3": [],
                "shortlist": [],
                "desk_confidence": 0.0,
                "urgency": "normal",
                "reason": "No intent probabilities available; escalated to human.",
            }

        ranked = sorted(intent_probs.items(), key=lambda item: item[1], reverse=True)
        top_intent, top_prob = ranked[0]
        top_desk = get_desk(top_intent)
        desk_probs = compute_desk_probabilities(intent_probs)
        fraud_prob = desk_probs.get("Fraud and security", 0.0)
        desk_confidence = min(1.0, desk_probs.get(top_desk, 0.0))
        shortlist = build_shortlist(intent_probs, qhat=qhat)
        has_red = has_red_word(masked_message)

        red_fraud_prob = float((cutoffs or {}).get("red_fraud_prob", 0.20))
        human_min_top_prob = float((cutoffs or {}).get("human_min_top_prob", 0.30))
        human_max_shortlist = int((cutoffs or {}).get("human_max_shortlist", 5))

        # Rule 1: Red alert (possible fraud/theft -> human first)
        if fraud_prob >= red_fraud_prob or has_red:
            fraud_top = next(
                (name for name, _ in ranked if get_desk(name) == "Fraud and security"),
                top_intent,
            )
            return {
                "lane": "red",
                "intent": fraud_top,
                "desk": "Fraud and security",
                "top3": ranked[:3],
                "shortlist": shortlist,
                "desk_confidence": round(max(fraud_prob, desk_confidence), 4),
                "urgency": "high",
                "reason": "Red alert: fraud probability >= 0.20 or red keyword detected.",
            }

        # Rule 2: Low confidence or wide shortlist -> human
        if top_prob < human_min_top_prob or len(shortlist) > human_max_shortlist:
            return {
                "lane": "human",
                "intent": top_intent,
                "desk": top_desk,
                "top3": ranked[:3],
                "shortlist": shortlist,
                "desk_confidence": round(desk_confidence, 4),
                "urgency": "normal",
                "reason": "Low top probability (< 0.30) or shortlist larger than 5.",
            }

        # Rule 3: Confident single intent or desk -> auto
        if (len(shortlist) <= 1 and top_prob >= 0.60) or desk_confidence >= auto_threshold:
            return {
                "lane": "auto",
                "intent": top_intent,
                "desk": top_desk,
                "top3": ranked[:3],
                "shortlist": shortlist,
                "desk_confidence": round(desk_confidence, 4),
                "urgency": "normal",
                "reason": "High confidence automatic route.",
            }

        # Rule 4: 2 or 3 plausible intents -> ask one clarifying question
        if len(shortlist) in (2, 3):
            return {
                "lane": "question",
                "intent": top_intent,
                "desk": top_desk,
                "top3": ranked[:3],
                "shortlist": shortlist[:2],
                "desk_confidence": round(desk_confidence, 4),
                "urgency": "normal",
                "reason": f"Shortlist size is {len(shortlist)}; asking one clarifying question.",
            }

        # Rule 5: Fallback -> human
        return {
            "lane": "human",
            "intent": top_intent,
            "desk": top_desk,
            "top3": ranked[:3],
            "shortlist": shortlist,
            "desk_confidence": round(desk_confidence, 4),
            "urgency": "normal",
            "reason": "Fallback to human review.",
        }
    except Exception as exc:
        return {
            "lane": "human",
            "intent": "unknown",
            "desk": DEFAULT_DESK,
            "top3": [],
            "shortlist": [],
            "desk_confidence": 0.0,
            "urgency": "normal",
            "reason": f"Routing fallback due to error: {exc}",
        }

