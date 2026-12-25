"""Rush Hour CSV loader and Harm Score calculator (Step 8)."""

import csv
from pathlib import Path

from backend.mock_data import SAMPLE_RUSHHOUR
from backend.security import mask_secrets

FRAUD_DESK = "Fraud and security"

_RUSHHOUR_CANDIDATES = (
    Path(__file__).resolve().parent / "rush_hour.csv",
    Path(__file__).resolve().parent.parent / "model_training" / "rush_hour.csv",
)


def compute_harm_points(
    true_desk: str,
    predicted_desk: str,
    lane: str = "auto",
    true_intent: str | None = None,
    option_intents: list[str] | None = None,
) -> float:
    """Compute Harm Score points per PROJECT.md Section 8 (lower is better)."""
    # 1. Fraud row always applies first.
    if true_desk == FRAUD_DESK:
        if lane == "red":
            return 0.0
        if lane == "baseline" and predicted_desk == FRAUD_DESK:
            return 0.0
        return 10.0

    # 2. Question lane outcomes
    if lane == "question":
        options = option_intents or []
        if true_intent and true_intent in options:
            return 0.5
        return 3.5

    # 3. False red alert or escalated to human
    if lane in ("red", "human"):
        return 1.0

    # 4. Auto route (or baseline auto-only)
    if predicted_desk != true_desk:
        return 3.0
    return 0.0


def _parse_bool_list(raw: str) -> list[str]:
    """Split pipe- or comma-separated option intents from CSV."""
    if not raw:
        return []
    sep = "|" if "|" in raw else ","
    return [item.strip() for item in raw.split(sep) if item.strip()]


def load_rushhour_rows(csv_path: Path | None = None) -> list[dict]:
    """Load rush_hour.csv if available, mask messages, and attach Harm Score points."""
    target = csv_path
    if target is None:
        target = next((p for p in _RUSHHOUR_CANDIDATES if p.is_file()), None)

    if target is None or not target.is_file():
        return SAMPLE_RUSHHOUR

    rows: list[dict] = []
    try:
        with target.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for rec in reader:
                masked_msg = mask_secrets(rec.get("message", ""))
                true_desk = rec.get("true_desk", "Cards").strip()
                true_intent = rec.get("true_intent", "").strip() or None
                base_desk = rec.get("baseline_desk", "Cards").strip()
                ours_lane = rec.get("ours_lane", "auto").strip()
                ours_desk = rec.get("ours_desk", "Cards").strip()
                options = _parse_bool_list(rec.get("option_intents", ""))

                base_pts = compute_harm_points(true_desk, base_desk, lane="baseline")
                ours_pts = compute_harm_points(
                    true_desk,
                    ours_desk,
                    lane=ours_lane,
                    true_intent=true_intent,
                    option_intents=options,
                )
                rows.append(
                    {
                        "message": masked_msg,
                        "true_desk": true_desk,
                        "baseline": {"desk": base_desk, "points": base_pts},
                        "ours": {"lane": ours_lane, "desk": ours_desk, "points": ours_pts},
                    }
                )
        return rows if rows else SAMPLE_RUSHHOUR
    except Exception:
        return SAMPLE_RUSHHOUR
