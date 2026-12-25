"""Collect known English/banking vocabulary from train_split.csv only (no training)."""

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRAIN_CSV = ROOT / "model_training" / "data" / "train_split.csv"
OUT_JSON = ROOT / "backend" / "known_words.json"


def tokenize_words(text: str) -> list[str]:
    """Extract lowercase alphabetic tokens of length >= 2."""
    return re.findall(r"[a-z]{2,}", str(text).lower())


def main() -> None:
    try:
        # Read only train_split.csv so val and test words never leak into the vocabulary.
        words: set[str] = set()
        with TRAIN_CSV.open("r", encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                words.update(tokenize_words(row.get("text", "")))

        OUT_JSON.write_text(json.dumps(sorted(words), indent=2), encoding="utf-8")
        print(f"Wrote {len(words)} unique words from train_split.csv -> {OUT_JSON}")
    except Exception as exc:
        raise RuntimeError(f"Failed to build known_words.json: {exc}") from exc


if __name__ == "__main__":
    main()
