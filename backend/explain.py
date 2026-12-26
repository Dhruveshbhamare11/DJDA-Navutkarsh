"""Explainability helpers for Step 9: Why (word-removal drop) and Flip It."""

from __future__ import annotations

from backend.predictor import IntentPredictor
from backend.routing import choose_lane, get_desk
from backend.security import mask_secrets

# Cap word-by-word probes so CPU latency stays low on long inputs.
_MAX_WORDS_TO_PROBE = 40


def explain_why(message: str, predictor: IntentPredictor) -> dict:
    """Remove one word at a time and measure the probability drop on the top intent."""
    # Always mask secrets before running perturbation or returning text.
    masked = mask_secrets(message)
    try:
        base_probs = predictor.predict_probs(masked)
        if not base_probs:
            return {
                "message": masked,
                "intent": "unknown",
                "desk": "Cards",
                "base_prob": 0.0,
                "word_impacts": [],
            }

        base_intent, base_prob = max(base_probs.items(), key=lambda item: item[1])
        base_desk = get_desk(base_intent)
        words = masked.split()[:_MAX_WORDS_TO_PROBE]

        # Measure leave-one-out confidence drop for each word.
        impacts: list[dict] = []
        for idx, word in enumerate(words):
            remaining = words[:idx] + words[idx + 1 :]
            reduced_text = " ".join(remaining).strip()
            if not reduced_text:
                new_prob = 0.0
            else:
                reduced_probs = predictor.predict_probs(reduced_text)
                new_prob = float(reduced_probs.get(base_intent, 0.0))
            # Positive drop means removing this word hurt confidence in base_intent.
            drop = round(base_prob - new_prob, 4)
            impacts.append(
                {
                    "word": word,
                    "drop": drop,
                    "new_prob": round(new_prob, 4),
                }
            )

        # Rank most influential words first for the UI.
        impacts.sort(key=lambda item: item["drop"], reverse=True)
        return {
            "message": masked,
            "intent": base_intent,
            "desk": base_desk,
            "base_prob": round(base_prob, 4),
            "word_impacts": impacts,
        }
    except Exception:
        # Return safe empty impacts if inference fails.
        return {
            "message": masked,
            "intent": "unknown",
            "desk": "Cards",
            "base_prob": 0.0,
            "word_impacts": [],
        }


def _summarize_route(masked_text: str, predictor: IntentPredictor, threshold: float) -> dict:
    """Run prediction + lane decision using the exact same cutoffs as /route."""
    probs = predictor.predict_probs(masked_text)
    decision = choose_lane(
        masked_text,
        probs,
        qhat=predictor.qhat,
        auto_threshold=threshold,
        cutoffs=predictor.cutoffs,
    )
    top_prob = decision["top3"][0][1] if decision["top3"] else 0.0
    return {
        "message": masked_text,
        "lane": decision["lane"],
        "intent": decision["intent"],
        "desk": decision["desk"],
        "top_prob": round(float(top_prob), 4),
    }


def flip_it(
    original_message: str,
    edited_message: str,
    predictor: IntentPredictor,
    auto_threshold: float | None = None,
) -> dict:
    """Compare original vs edited message to show when intent, desk, or lane flips."""
    # Default auto threshold matches router.json unless slider overrides it.
    default_auto = float(predictor.cutoffs.get("auto_desk_conf", 0.90))
    threshold = default_auto if auto_threshold is None else auto_threshold
    masked_orig = mask_secrets(original_message)
    masked_edit = mask_secrets(edited_message)

    try:
        orig_summary = _summarize_route(masked_orig, predictor, threshold)
        edit_summary = _summarize_route(masked_edit, predictor, threshold)

        return {
            "original": orig_summary,
            "flipped": edit_summary,
            "intent_changed": orig_summary["intent"] != edit_summary["intent"],
            "lane_changed": orig_summary["lane"] != edit_summary["lane"],
            "desk_changed": orig_summary["desk"] != edit_summary["desk"],
        }
    except Exception:
        # Provide safe fallback comparison on unexpected error.
        fallback = {"message": masked_orig, "lane": "human", "intent": "unknown", "desk": "Cards", "top_prob": 0.0}
        return {
            "original": fallback,
            "flipped": fallback,
            "intent_changed": False,
            "lane_changed": False,
            "desk_changed": False,
        }

