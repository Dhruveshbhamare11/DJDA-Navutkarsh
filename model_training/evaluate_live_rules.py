"""Recompute test Harm Score & rush_hour.csv using the live backend/routing.py rules."""

import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.collisions import resolve_question
from backend.harm_score import compute_harm_points
from backend.replies_loader import RepliesStore
from backend.routing import choose_lane, get_desk
from backend.security import mask_secrets
from evaluate import predict_logits

DATA_DIR = ROOT / "model_training" / "data"
OUTPUT_DIR = ROOT / "model_training" / "output"
BACKEND_DATA_DIR = ROOT / "backend" / "data"


def main() -> None:
    """Evaluate baseline and live backend routing rules on test.csv."""
    try:
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA is required for fast batch evaluation.")
        device = torch.device("cuda")

        # Load test split and calibrated router parameters (T, qhat, cutoffs).
        test_df = pd.read_csv(DATA_DIR / "test.csv")
        router = json.loads((OUTPUT_DIR / "model" / "router.json").read_text(encoding="utf-8"))
        labels = router["labels"]
        T = float(router["T"])
        qhat = float(router["qhat"])
        cutoffs = router["cutoffs"]
        auto_thresh = float(cutoffs.get("auto_desk_conf", 0.90))

        texts = test_df["text"].tolist()
        y_true = test_df["label"].values

        # Compute baseline (E0) and fine-tuned (E6_s44) logits once on GPU.
        base_logits = predict_logits(str(ROOT / "model_training" / "checkpoints" / "E0"), texts, y_true.tolist(), device)
        base_pred = base_logits.argmax(axis=1)

        our_logits = predict_logits(str(OUTPUT_DIR / "model"), texts, y_true.tolist(), device)
        our_probs = torch.softmax(torch.tensor(our_logits) / T, dim=1).numpy()

        ours_harm = []
        rush_rows = []
        replies_store = RepliesStore()
        for i, text in enumerate(texts):
            # Mask any sensitive digits before routing or writing rush_hour.csv.
            masked = mask_secrets(text)
            true_intent = labels[y_true[i]]
            true_desk = get_desk(true_intent)
            base_intent = labels[base_pred[i]]
            base_desk = get_desk(base_intent)

            prob_dict = {labels[j]: float(our_probs[i, j]) for j in range(len(labels))}
            decision = choose_lane(
                masked,
                prob_dict,
                qhat=qhat,
                auto_threshold=auto_thresh,
                cutoffs=cutoffs,
            )
            # Count the actual options shown to customers (excluding 'None of these').
            if decision["lane"] == "question":
                resolved = resolve_question(decision["shortlist"], replies_store)
                opt_intents = [
                    opt["intent"]
                    for opt in resolved["options"]
                    if opt["intent"] != "none_of_these"
                ]
            else:
                opt_intents = []
            b_pts = compute_harm_points(true_desk, base_desk, lane="baseline")
            o_pts = compute_harm_points(
                true_desk,
                decision["desk"],
                lane=decision["lane"],
                true_intent=true_intent,
                option_intents=opt_intents,
            )
            ours_harm.append(o_pts)

            top2 = decision["top3"][1][0] if len(decision["top3"]) > 1 else decision["intent"]
            top1_prob = decision["top3"][0][1] if decision["top3"] else 0.0
            rush_rows.append(
                {
                    "message": masked,
                    "true_intent": true_intent,
                    "true_desk": true_desk,
                    "baseline_intent": base_intent,
                    "baseline_desk": base_desk,
                    "baseline_points": b_pts,
                    "top1_intent": decision["intent"],
                    "top2_intent": top2,
                    "top_prob": round(float(top1_prob), 6),
                    "desk": decision["desk"],
                    "desk_conf": round(float(decision["desk_confidence"]), 6),
                    "shortlist_size": len(decision["shortlist"]),
                    "lane": decision["lane"],
                    "ours_points": o_pts,
                }
            )

        # Persist updated Harm Score and Rush Hour replay CSV for backend/data/.
        live_harm_mean = float(np.mean(ours_harm))
        metrics_path = OUTPUT_DIR / "metrics.json"
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        metrics["fine_tuned"]["harm_score_with_lanes_mean"] = live_harm_mean
        metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

        BACKEND_DATA_DIR.mkdir(parents=True, exist_ok=True)
        rush_df = pd.DataFrame(rush_rows)
        rush_df.to_csv(OUTPUT_DIR / "rush_hour.csv", index=False)
        rush_df.to_csv(BACKEND_DATA_DIR / "rush_hour.csv", index=False)

        print(f"Live backend routing Harm Score (with lanes): {live_harm_mean:.4f} (total {sum(ours_harm):.1f} / {len(texts)})")
        print(f"Updated {metrics_path} and {BACKEND_DATA_DIR / 'rush_hour.csv'}")
    except Exception as exc:
        raise RuntimeError(f"Live rule evaluation failed: {exc}") from exc


if __name__ == "__main__":
    main()
