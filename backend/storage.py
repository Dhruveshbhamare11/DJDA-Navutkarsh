"""Masked feedback persistence to corrections.csv (Step 7)."""

import csv
from datetime import datetime, timezone
from pathlib import Path

from backend.security import mask_secrets

_DEFAULT_CORRECTIONS_PATH = Path(__file__).resolve().parent / "corrections.csv"


def save_masked_feedback(
    message: str,
    correct_intent: str,
    csv_path: Path | None = None,
) -> str:
    """Mask secrets in message and append a correction row to corrections.csv."""
    target = csv_path or _DEFAULT_CORRECTIONS_PATH
    masked = mask_secrets(message)
    timestamp = datetime.now(timezone.utc).isoformat()

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        write_header = not target.is_file() or target.stat().st_size == 0
        with target.open("a", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            if write_header:
                writer.writerow(["timestamp", "message", "correct_intent"])
            writer.writerow([timestamp, masked, correct_intent.strip()])
        return masked
    except Exception as exc:
        raise RuntimeError(f"Failed to write corrections.csv: {exc}") from exc

