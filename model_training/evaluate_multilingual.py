"""Evaluate testing/multilingual.csv per language (accuracy & missed theft count)."""

import csv
import time
from pathlib import Path

from backend.cases import CaseStore
from backend.pipeline import route_message_core
from backend.predictor import IntentPredictor
from backend.replies_loader import RepliesStore


def main() -> None:
    csv_path = Path(__file__).resolve().parent.parent / "testing" / "multilingual.csv"
    predictor = IntentPredictor()
    if predictor.is_safe_mode:
        # Allow running with mock classifier when DistilBERT weights are absent,
        # while still exercising real local MarianMT translation.
        predictor.mode = "mock"
        predictor.safe_mode = False
    replies_store = RepliesStore()
    case_store = CaseStore()

    stats: dict[str, dict] = {}
    with csv_path.open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))

    for row in rows:
        lang = row["language"].strip().lower()
        msg = row["message"].strip()
        expected = row["expected_desk"].strip()
        bucket = stats.setdefault(
            lang, {"total": 0, "correct": 0, "theft_total": 0, "theft_missed": 0, "latencies_ms": []}
        )
        t0 = time.perf_counter()
        res = route_message_core(msg, predictor, replies_store, case_store, language=lang)
        dt_ms = (time.perf_counter() - t0) * 1000.0

        bucket["total"] += 1
        bucket["latencies_ms"].append(dt_ms)
        if res.desk == expected:
            bucket["correct"] += 1
        if expected == "Fraud and security":
            bucket["theft_total"] += 1
            if res.lane != "red":
                bucket["theft_missed"] += 1

    print(f"Predictor mode: {predictor.mode}")
    for lang, b in stats.items():
        acc = (b["correct"] / b["total"] * 100.0) if b["total"] else 0.0
        avg_ms = sum(b["latencies_ms"]) / len(b["latencies_ms"]) if b["latencies_ms"] else 0.0
        print(
            f"Language={lang}: {b['correct']}/{b['total']} ({acc:.1f}%) | "
            f"Theft missed={b['theft_missed']}/{b['theft_total']} | Avg latency={avg_ms:.1f} ms"
        )


if __name__ == "__main__":
    main()
