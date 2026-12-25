"""Final one-time evaluation on test.csv for baseline (E0) and the chosen model."""

import argparse
import json
import os
import shutil

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import accuracy_score, f1_score
from torch.utils.data import DataLoader
from transformers import AutoModelForSequenceClassification, AutoTokenizer, DataCollatorWithPadding

from routing_utils import (
    compute_ece,
    harm_points_auto_only,
    harm_points_ours,
    intent_to_desk,
    mask_secrets,
    route_message,
)
from train import TokenizedDataset

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")


@torch.no_grad()
def predict_logits(ckpt_dir: str, texts: list[str], labels_list: list[int], device: torch.device) -> np.ndarray:
    tok = AutoTokenizer.from_pretrained(ckpt_dir)
    model = AutoModelForSequenceClassification.from_pretrained(ckpt_dir).to(device)
    model.eval()
    ds = TokenizedDataset(texts, labels_list, tok, max_length=128)
    loader = DataLoader(ds, batch_size=64, shuffle=False, collate_fn=DataCollatorWithPadding(tok), pin_memory=True)
    out = []
    for batch in loader:
        with torch.amp.autocast("cuda", dtype=torch.float16):
            logits = model(
                input_ids=batch["input_ids"].to(device, non_blocking=True),
                attention_mask=batch["attention_mask"].to(device, non_blocking=True),
            ).logits
        out.append(logits.float().cpu())
    return torch.cat(out, dim=0).numpy()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline_dir", required=True)
    parser.add_argument("--model_dir", required=True)
    parser.add_argument("--router_json", required=True)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available. Refusing to run on CPU.")
    device = torch.device("cuda")

    test_df = pd.read_csv(os.path.join(DATA_DIR, "test.csv"))
    with open(args.router_json, encoding="utf-8") as f:
        router = json.load(f)
    labels = router["labels"]
    T = float(router["T"])
    qhat = float(router["qhat"])
    cutoffs = router["cutoffs"]

    texts = test_df["text"].tolist()
    y_true = test_df["label"].values

    base_logits = predict_logits(args.baseline_dir, texts, y_true.tolist(), device)
    base_pred = base_logits.argmax(axis=1)

    our_logits = predict_logits(args.model_dir, texts, y_true.tolist(), device)
    our_probs_raw = torch.softmax(torch.tensor(our_logits), dim=1).numpy()
    our_probs = torch.softmax(torch.tensor(our_logits) / T, dim=1).numpy()
    our_pred = our_probs.argmax(axis=1)

    sets = our_probs >= (1.0 - qhat)
    coverage = float(sets[np.arange(len(y_true)), y_true].mean())
    avg_shortlist = float(sets.sum(axis=1).mean())

    # Compute Harm Score on test for baseline, our model auto-only, and our model with lanes
    base_harm, auto_only_harm, ours_harm = [], [], []
    rush_rows = []
    for i, text in enumerate(texts):
        true_intent = labels[y_true[i]]
        true_desk = intent_to_desk(true_intent)
        base_intent = labels[base_pred[i]]
        base_desk = intent_to_desk(base_intent)

        route = route_message(our_probs[i], text, labels, qhat, cutoffs)
        b_pts = harm_points_auto_only(base_desk, true_desk)
        a_pts = harm_points_auto_only(route["desk"], true_desk)
        o_pts = harm_points_ours(route, true_intent, true_desk)

        base_harm.append(b_pts)
        auto_only_harm.append(a_pts)
        ours_harm.append(o_pts)

        rush_rows.append(
            {
                "message": mask_secrets(text),
                "true_intent": true_intent,
                "true_desk": true_desk,
                "baseline_intent": base_intent,
                "baseline_desk": base_desk,
                "baseline_points": b_pts,
                "top1_intent": route["top_intent"],
                "top2_intent": route["second_intent"],
                "top_prob": round(route["top_prob"], 6),
                "desk": route["desk"],
                "desk_conf": round(route["desk_conf"], 6),
                "fraud_desk_prob": round(route["fraud_prob"], 6),
                "shortlist_size": route["shortlist_size"],
                "lane": route["lane"],
                "ours_points": o_pts,
            }
        )

    report = {
        "baseline": {
            "accuracy": float(accuracy_score(y_true, base_pred)),
            "macro_f1": float(f1_score(y_true, base_pred, average="macro")),
            "harm_score_mean": float(np.mean(base_harm)),
        },
        "fine_tuned": {
            "accuracy": float(accuracy_score(y_true, our_pred)),
            "macro_f1": float(f1_score(y_true, our_pred, average="macro")),
            "ece_before_T": compute_ece(our_probs_raw, y_true),
            "ece_after_T": compute_ece(our_probs, y_true),
            "shortlist_coverage": coverage,
            "average_shortlist_size": avg_shortlist,
            "temperature": T,
            "qhat": qhat,
            "harm_score_auto_only_mean": float(np.mean(auto_only_harm)),
            "harm_score_with_lanes_mean": float(np.mean(ours_harm)),
        },
    }

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    final_model_dir = os.path.join(OUTPUT_DIR, "model")
    if os.path.exists(final_model_dir):
        shutil.rmtree(final_model_dir)
    shutil.copytree(args.model_dir, final_model_dir)
    shutil.copy2(args.router_json, os.path.join(final_model_dir, "router.json"))

    with open(os.path.join(OUTPUT_DIR, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    pd.DataFrame(rush_rows).to_csv(os.path.join(OUTPUT_DIR, "rush_hour.csv"), index=False)

    mistakes = []
    for i in np.where(our_pred != y_true)[0]:
        mistakes.append(
            {
                "message": mask_secrets(texts[i]),
                "true_intent": labels[y_true[i]],
                "pred_intent": labels[our_pred[i]],
                "conf": round(float(our_probs[i].max()), 6),
            }
        )
    pd.DataFrame(mistakes).to_csv(os.path.join(OUTPUT_DIR, "mistakes.csv"), index=False)

    print(json.dumps(report, indent=2))
    print(f"Saved final outputs to {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
