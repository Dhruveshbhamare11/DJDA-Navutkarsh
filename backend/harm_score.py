"""Rush Hour CSV loader and Harm Score calculator (Step 8)."""

from __future__ import annotations

import csv
from pathlib import Path

from backend.mock_data import SAMPLE_RUSHHOUR
from backend.security import mask_secrets

FRAUD_DESK = "Fraud and security"

# Search backend/ first, then model_training/ for Person 1's replay CSV.
_RUSHHOUR_CANDIDATES = (
    Path(__file__).resolve().parent / "data" / "rush_hour.csv",
    Path(__file__).resolve().parent / "rush_hour.csv",
    Path(__file__).resolve().parent.parent / "model_training" / "output" / "rush_hour.csv",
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
    # 1. Fraud row always applies first because missed fraud is highest harm.
    if true_desk == FRAUD_DESK:
        if lane == "red":
            return 0.0
        if lane == "baseline" and predicted_desk == FRAUD_DESK:
            return 0.0
        return 10.0

    # 2. Question lane outcomes: 0.5 if true intent was offered, else 3.5.
    if lane == "question":
        options = option_intents or []
        if true_intent and true_intent in options:
            return 0.5
        return 3.5

    # 3. False red alert or escalated to human costs 1.0 agent-review point.
    if lane in ("red", "human"):
        return 1.0

    # 4. Auto route (or baseline auto-only): 3.0 if wrong desk, 0.0 if exact.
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

    # Return labeled SAMPLE rows until rush_hour.csv is delivered.
    if target is None or not target.is_file():
        return SAMPLE_RUSHHOUR

    rows: list[dict] = []
    try:
        with target.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for rec in reader:
                # Mask every replay message before returning to the UI.
                masked_msg = mask_secrets(rec.get("message", ""))
                true_desk = rec.get("true_desk", "Cards").strip()
                true_intent = rec.get("true_intent", "").strip() or None
                base_desk = rec.get("baseline_desk", "Cards").strip()
                ours_lane = (rec.get("ours_lane") or rec.get("lane") or "auto").strip()
                ours_desk = (rec.get("ours_desk") or rec.get("desk") or "Cards").strip()
                options = _parse_bool_list(rec.get("option_intents", ""))
                if not options and rec.get("top1_intent"):
                    options = [x for x in (rec.get("top1_intent", "").strip(), rec.get("top2_intent", "").strip()) if x]

                # Score baseline (auto-only) vs ours (lane-aware) side by side.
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
        # Fall back to sample rows if CSV parsing fails.
        return SAMPLE_RUSHHOUR
