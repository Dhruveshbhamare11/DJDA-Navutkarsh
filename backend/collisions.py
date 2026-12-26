"""Intent Collision Resolver loading validation-derived pairs from testing/collisions.json."""

from __future__ import annotations

import json
from pathlib import Path

_COLLISIONS_PATH = Path(__file__).resolve().parent.parent / "testing" / "collisions.json"
_GENERAL_QUESTION = "To connect you with the right team, which of these best matches your issue?"


def load_collisions(path: Path | None = None) -> list[dict]:
    """Load collision pairs from testing/collisions.json with safe empty fallback."""
    target = path or _COLLISIONS_PATH
    try:
        if target.is_file():
            data = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
    except Exception:
        pass
    return []


def resolve_question(
    shortlist: list[tuple[str, float]],
    replies_store,
    collisions: list[dict] | None = None,
) -> dict:
    """Pick best matching collision question, up to 3 shortlist options + 'None of these'."""
    entries = collisions if collisions is not None else load_collisions()
    prob_map = {name: float(prob) for name, prob in shortlist}
    # Cap clarifying options to at most 3 intents from the conformal shortlist.
    shortlist_top3 = [name for name, _ in shortlist[:3]]

    # Find the validation-derived collision pair with highest combined probability.
    best_entry = None
    best_score = -1.0
    for entry in entries:
        pair = entry.get("pair", [])
        if len(pair) == 2 and pair[0] in prob_map and pair[1] in prob_map:
            combined = prob_map[pair[0]] + prob_map[pair[1]]
            if combined > best_score:
                best_score = combined
                best_entry = entry

    # Fall back to a general question and RepliesStore labels if no pair matches.
    custom_labels = best_entry.get("labels", {}) if best_entry else {}
    question = (
        str(best_entry.get("question"))
        if best_entry and best_entry.get("question")
        else _GENERAL_QUESTION
    )
    confused = list(best_entry.get("pair", [])) if best_entry else shortlist_top3[:2]

    # Always append 'None of these' so customers are never forced into a wrong intent.
    options = [
        {
            "intent": intent_name,
            "label": str(custom_labels.get(intent_name) or replies_store.get_question_label(intent_name)),
        }
        for intent_name in shortlist_top3
    ]
    options.append({"intent": "none_of_these", "label": "None of these"})

    return {
        "question": question,
        "options": options,
        "confused": confused,
    }
