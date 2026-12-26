"""Step 1: Validation-only error analysis (never touches test.csv)."""

import argparse
from collections import Counter
import json
import os

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import f1_score

from evaluate import predict_logits

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")


def main():
    parser = argparse.ArgumentParser()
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
    logits = predict_logits(args.model_dir, texts, y_true.tolist(), device)
    probs = torch.softmax(torch.tensor(logits), dim=1).numpy()
    y_pred = probs.argmax(axis=1)
    confs = probs.max(axis=1)

    per_f1 = f1_score(y_true, y_pred, average=None, labels=list(range(len(labels))))
    f1_rows = sorted([(labels[i], float(per_f1[i])) for i in range(len(labels))], key=lambda x: x[1])
    print("Lowest 15 per-intent F1 on validation:")
    for name, val in f1_rows[:15]:
        print(f"  {name:45s} F1={val:.4f}")

    pairs = Counter()
    low_correct = []
    high_wrong = []
    for i, text in enumerate(texts):
        t_lbl = labels[y_true[i]]
        p_lbl = labels[y_pred[i]]
        c = float(confs[i])
        if y_true[i] != y_pred[i]:
            pairs[(t_lbl, p_lbl)] += 1
            high_wrong.append((c, t_lbl, p_lbl, text))
        else:
            low_correct.append((c, t_lbl, text))

    print("\nTop 15 confused pairs on validation:")
    for (t_lbl, p_lbl), cnt in pairs.most_common(15):
        print(f"  {t_lbl} -> {p_lbl}: {cnt}")

    low_correct.sort(key=lambda x: x[0])
    print("\nLowest-confidence 10 correct validation rows:")
    for c, t_lbl, text in low_correct[:10]:
        print(f"  conf={c:.3f} | {t_lbl} | {text}")

    high_wrong.sort(key=lambda x: x[0], reverse=True)
    print("\nHighest-confidence 10 wrong validation rows:")
    for c, t_lbl, p_lbl, text in high_wrong[:10]:
        print(f"  conf={c:.3f} | true={t_lbl} pred={p_lbl} | {text}")

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    pd.DataFrame(f1_rows, columns=["intent", "val_f1"]).to_csv(
        os.path.join(OUTPUT_DIR, "val_per_intent_f1.csv"), index=False
    )


if __name__ == "__main__":
    main()

