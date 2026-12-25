"""Step 5: Temperature scaling, conformal shortlist, and lane cut-off tuning (validation only)."""

import argparse
import json
import os

import numpy as np
import pandas as pd
import torch

from evaluate import predict_logits
from routing_utils import (
    compute_ece,
    harm_points_auto_only,
    harm_points_ours,
    intent_to_desk,
    mask_secrets,
    route_message,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")


def fit_temperature(logits: np.ndarray, y_true: np.ndarray) -> float:
    """Fit scalar temperature T on validation logits using LBFGS."""
    lv = torch.tensor(logits, dtype=torch.float32)
    yv = torch.tensor(y_true, dtype=torch.long)
    log_t = torch.zeros(1, requires_grad=True)
    opt = torch.optim.LBFGS([log_t], lr=0.1, max_iter=100)

    def closure():
        opt.zero_grad()
        loss = torch.nn.functional.cross_entropy(lv / log_t.exp(), yv)
        loss.backward()
        return loss

    opt.step(closure)
    return float(log_t.exp().item())


def eval_cutoffs(probs, texts, y_true, labels, qhat, cutoffs):
    """Evaluate a set of lane cut-offs on validation."""
    lanes, harms, auto_ok = [], [], []
    for i, text in enumerate(texts):
        true_intent = labels[y_true[i]]
        true_desk = intent_to_desk(true_intent)
        route = route_message(probs[i], text, labels, qhat, cutoffs)
        lanes.append(route["lane"])
        harms.append(harm_points_ours(route, true_intent, true_desk))
        if route["lane"] == "auto":
            auto_ok.append(1.0 if route["desk"] == true_desk else 0.0)

    n = len(texts)
    auto_n = sum(1 for l in lanes if l == "auto")
    human_n = sum(1 for l in lanes if l == "human")
    red_n = sum(1 for l in lanes if l == "red")
    q_n = sum(1 for l in lanes if l == "question")
    return {
        "auto_share": auto_n / n,
        "auto_acc": float(np.mean(auto_ok)) if auto_ok else 0.0,
        "human_share": (human_n + red_n) / n,
        "red_share": red_n / n,
        "question_share": q_n / n,
        "harm_score": float(np.mean(harms)),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline_dir", default=os.path.join(BASE_DIR, "checkpoints", "E0"))
    parser.add_argument("--model_dir", default=os.path.join(BASE_DIR, "checkpoints", "E6_s44"))
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available.")
    device = torch.device("cuda")

    val_df = pd.read_csv(os.path.join(DATA_DIR, "val_split.csv"))
    with open(os.path.join(DATA_DIR, "labels.json"), encoding="utf-8") as f:
        labels = json.load(f)

    texts = val_df["text"].tolist()
    y_true = val_df["label"].values

    base_logits = predict_logits(args.baseline_dir, texts, y_true.tolist(), device)
    base_pred = base_logits.argmax(axis=1)

    our_logits = predict_logits(args.model_dir, texts, y_true.tolist(), device)
    probs_before = torch.softmax(torch.tensor(our_logits), dim=1).numpy()
    ece_before = compute_ece(probs_before, y_true)

    T = fit_temperature(our_logits, y_true)
    probs_after = torch.softmax(torch.tensor(our_logits) / T, dim=1).numpy()
    ece_after = compute_ece(probs_after, y_true)

    # Conformal prediction shortlist at 95% target
    scores = 1.0 - probs_after[np.arange(len(y_true)), y_true]
    q = min(1.0, float(np.ceil((len(scores) + 1) * 0.95) / len(scores)))
    qhat = float(np.quantile(scores, q, method="higher"))
    sets = probs_after >= (1.0 - qhat)

    print(f"Temperature T = {T:.4f}")
    print(f"Calibration Error (ECE): before T = {ece_before:.4f} -> after T = {ece_after:.4f}")
    print(
        f"Conformal shortlist (95% target): qhat = {qhat:.6f}, "
        f"val coverage = {sets[np.arange(len(y_true)), y_true].mean():.4f}, "
        f"avg shortlist size = {sets.sum(axis=1).mean():.2f}"
    )

    # Baseline and auto-only Harm Score on validation
    base_harm = np.mean(
        [harm_points_auto_only(intent_to_desk(labels[base_pred[i]]), intent_to_desk(labels[y_true[i]])) for i in range(len(y_true))]
    )
    auto_only_harm = np.mean(
        [harm_points_auto_only(intent_to_desk(labels[probs_after[i].argmax()]), intent_to_desk(labels[y_true[i]])) for i in range(len(y_true))]
    )
    print(f"Validation Harm Score -> Baseline (E0): {base_harm:.4f} | Ours (auto-only): {auto_only_harm:.4f}\n")

    # Sweep cut-offs
    candidates = []
    for red_p in (0.15, 0.20, 0.25, 0.30):
        for min_top in (0.25, 0.30, 0.40):
            for auto_dc in (0.85, 0.90, 0.95):
                cutoffs = {
                    "red_fraud_prob": red_p,
                    "human_min_top_prob": min_top,
                    "human_max_shortlist": 5,
                    "auto_desk_conf": auto_dc,
                }
                res = eval_cutoffs(probs_after, texts, y_true, labels, qhat, cutoffs)
                candidates.append((cutoffs, res))

    # Show default Part C starting cut-offs + top 8 by Harm Score
    default_c = {"red_fraud_prob": 0.20, "human_min_top_prob": 0.30, "human_max_shortlist": 5, "auto_desk_conf": 0.90}
    default_res = eval_cutoffs(probs_after, texts, y_true, labels, qhat, default_c)

    candidates.sort(key=lambda x: (x[1]["harm_score"], -x[1]["auto_acc"]))
    print("Cut-off sweep (red_p, min_top, auto_desk_conf | auto_share, auto_acc, human_share, red_share, q_share, harm_score):")
    print(
        f"  DEFAULT (0.20, 0.30, 0.90) | auto={default_res['auto_share']*100:5.1f}% "
        f"auto_acc={default_res['auto_acc']*100:5.1f}% human={default_res['human_share']*100:5.1f}% "
        f"(red={default_res['red_share']*100:4.1f}%) q={default_res['question_share']*100:4.1f}% "
        f"harm={default_res['harm_score']:.4f}"
    )
    for c, r in candidates[:8]:
        print(
            f"  ({c['red_fraud_prob']:.2f}, {c['human_min_top_prob']:.2f}, {c['auto_desk_conf']:.2f})        | "
            f"auto={r['auto_share']*100:5.1f}% auto_acc={r['auto_acc']*100:5.1f}% "
            f"human={r['human_share']*100:5.1f}% (red={r['red_share']*100:4.1f}%) "
            f"q={r['question_share']*100:4.1f}% harm={r['harm_score']:.4f}"
        )

    best_cutoffs, best_res = candidates[0]
    print(f"\nRecommended cut-offs: {best_cutoffs} -> Harm Score {best_res['harm_score']:.4f}")

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    router_path = os.path.join(OUTPUT_DIR, "router.json")
    with open(router_path, "w", encoding="utf-8") as f:
        json.dump({"labels": labels, "T": T, "qhat": qhat, "cutoffs": best_cutoffs}, f, indent=2)

    # Save val_predictions.csv
    val_rows = []
    for i, text in enumerate(texts):
        route = route_message(probs_after[i], text, labels, qhat, best_cutoffs)
        val_rows.append(
            {
                "message": mask_secrets(text),
                "true_intent": labels[y_true[i]],
                "baseline_intent": labels[base_pred[i]],
                "top1_intent": route["top_intent"],
                "top2_intent": route["second_intent"],
                "top_prob": round(route["top_prob"], 6),
                "desk": route["desk"],
                "desk_conf": round(route["desk_conf"], 6),
                "fraud_desk_prob": round(route["fraud_prob"], 6),
                "shortlist_size": route["shortlist_size"],
                "lane": route["lane"],
            }
        )
    pd.DataFrame(val_rows).to_csv(os.path.join(OUTPUT_DIR, "val_predictions.csv"), index=False)
    print(f"Saved {router_path} and val_predictions.csv")


if __name__ == "__main__":
    main()
