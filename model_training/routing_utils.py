"""Shared desk mapping, secret masking, lane rules, and Harm Score helpers (Part C)."""

import re
import numpy as np

DESK_RULES = [
    (["lost_or_stolen", "compromised", "not_recognised", "swallowed"], "Fraud and security"),
    (["top_up", "topping"], "Top-ups"),
    (["transfer", "beneficiary", "receiving_money"], "Transfers"),
    (["cash", "atm"], "Cash and ATM"),
    (["exchange", "fiat"], "Currency exchange"),
    (["refund", "charge", "payment", "direct_debit", "transaction"], "Card payments and refunds"),
    (["identity", "verify", "passcode", "pin", "personal", "terminate", "age_limit", "country", "phone"], "Account and identity"),
]

RED_WORDS = ("stolen", "fraud", "hacked", "scam", "someone used", "didn't make", "unauthorised")


def intent_to_desk(intent_name: str) -> str:
    """Map an intent name to its desk using the first matching rule in Part C."""
    for keywords, desk in DESK_RULES:
        if any(kw in intent_name for kw in keywords):
            return desk
    return "Cards"


def mask_secrets(text: str) -> str:
    """Mask card numbers, PINs, and OTPs (4+ digits or grouped card digits) with ****."""
    s = re.sub(r"\b(?:\d{4}[-\s]?){2,4}\d{2,4}\b", "****", str(text))
    s = re.sub(r"\b\d{4,}\b", "****", s)
    return s


def has_red_word(text: str) -> bool:
    low = str(text).lower()
    return any(w in low for w in RED_WORDS)


def compute_ece(probs: np.ndarray, y_true: np.ndarray, n_bins: int = 15) -> float:
    """Expected Calibration Error (ECE) for top-1 predicted probabilities."""
    confs = probs.max(axis=1)
    preds = probs.argmax(axis=1)
    accs = (preds == y_true).astype(float)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        mask = (confs > lo) & (confs <= hi) if i > 0 else (confs >= lo) & (confs <= hi)
        if mask.any():
            ece += (mask.sum() / n) * abs(accs[mask].mean() - confs[mask].mean())
    return float(ece)


def route_message(probs: np.ndarray, text: str, labels: list[str], qhat: float, cutoffs: dict) -> dict:
    """Apply Part C lane rules to a single probability vector over 77 intents."""
    try:
        # Rank top-1 and top-2 intents for auto-routing and one-question options.
        top_idx = int(probs.argmax())
        top_prob = float(probs[top_idx])
        top2_idx = probs.argsort()[::-1][:2]
        top2_intents = [labels[i] for i in top2_idx]

        # Sum intent probabilities per support desk for desk-level confidence.
        desk_probs = {}
        for i, name in enumerate(labels):
            d = intent_to_desk(name)
            desk_probs[d] = desk_probs.get(d, 0.0) + float(probs[i])

        pred_desk = intent_to_desk(labels[top_idx])
        desk_conf = desk_probs[pred_desk]
        fraud_prob = desk_probs.get("Fraud and security", 0.0)
        # Conformal shortlist counts intents above the calibrated 1 - qhat threshold.
        shortlist_size = int((probs >= (1.0 - qhat)).sum())

        # Read tuned validation cut-offs with Part C defaults as fallbacks.
        red_thresh = cutoffs.get("red_fraud_prob", 0.20)
        human_min_top = cutoffs.get("human_min_top_prob", 0.30)
        human_max_shortlist = cutoffs.get("human_max_shortlist", 5)
        auto_desk_conf = cutoffs.get("auto_desk_conf", 0.90)

        # Evaluate lanes in strict Part C priority order: red -> human -> auto -> question -> human.
        if fraud_prob >= red_thresh or has_red_word(text):
            lane = "red"
        elif top_prob < human_min_top or shortlist_size > human_max_shortlist:
            lane = "human"
        elif shortlist_size <= 1 or desk_conf >= auto_desk_conf:
            lane = "auto"
        elif shortlist_size in (2, 3):
            lane = "question"
        else:
            lane = "human"

        return {
            "lane": lane,
            "top_intent": labels[top_idx],
            "second_intent": top2_intents[1],
            "top_prob": top_prob,
            "desk": pred_desk,
            "desk_conf": desk_conf,
            "fraud_prob": fraud_prob,
            "shortlist_size": shortlist_size,
            "top2_intents": top2_intents,
        }
    except Exception as exc:
        # Fail safe to human review if probability vector or label list is malformed.
        raise ValueError(f"Failed to route message: {exc}") from exc


def harm_points_ours(route: dict, true_intent: str, true_desk: str) -> float:
    """Compute Part C Harm Score points for our routed prediction."""
    lane = route["lane"]
    if true_desk == "Fraud and security" and lane != "red":
        return 10.0
    if lane == "red":
        return 0.0 if true_desk == "Fraud and security" else 1.0
    if lane == "human":
        return 1.0
    if lane == "auto":
        return 0.0 if route["desk"] == true_desk else 3.0
    if lane == "question":
        return 0.5 if true_intent in route["top2_intents"] else 3.5
    return 1.0


def harm_points_auto_only(pred_desk: str, true_desk: str) -> float:
    """Compute Harm Score points when a model always auto-routes (e.g., baseline or auto-only)."""
    if true_desk == "Fraud and security" and pred_desk != "Fraud and security":
        return 10.0
    return 0.0 if pred_desk == true_desk else 3.0
