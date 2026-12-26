"""Step 2 (E12): 5-fold out-of-fold label-noise detection on train_split.csv only."""

import json
import os
import time

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold
import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    DataCollatorWithPadding,
    get_linear_schedule_with_warmup,
)

from train import DATA_DIR, MODEL_NAME, OUTPUT_DIR, TokenizedDataset, set_seed


def main():
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available. Refusing to run on CPU.")
    device = torch.device("cuda")
    set_seed(42)

    train_df = pd.read_csv(os.path.join(DATA_DIR, "train_split.csv"))
    with open(os.path.join(DATA_DIR, "labels.json"), encoding="utf-8") as f:
        labels = json.load(f)

    texts = train_df["text"].tolist()
    y = train_df["label"].values
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    collator = DataCollatorWithPadding(tokenizer=tokenizer)

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    oof_probs = np.zeros((len(train_df), len(labels)), dtype=np.float32)

    t0 = time.time()
    for fold, (tr_idx, va_idx) in enumerate(skf.split(texts, y), start=1):
        tr_ds = TokenizedDataset([texts[i] for i in tr_idx], [int(y[i]) for i in tr_idx], tokenizer, 128)
        va_ds = TokenizedDataset([texts[i] for i in va_idx], [int(y[i]) for i in va_idx], tokenizer, 128)
        tr_loader = DataLoader(tr_ds, batch_size=32, shuffle=True, collate_fn=collator, pin_memory=True)
        va_loader = DataLoader(va_ds, batch_size=64, shuffle=False, collate_fn=collator, pin_memory=True)

        model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME, num_labels=len(labels)).to(device)
        opt = torch.optim.AdamW(model.parameters(), lr=3e-5, weight_decay=0.01)
        sched = get_linear_schedule_with_warmup(opt, int(0.1 * 6 * len(tr_loader)), 6 * len(tr_loader))
        scaler = torch.amp.GradScaler("cuda")

        for _ in range(6):
            model.train()
            for batch in tr_loader:
                opt.zero_grad(set_to_none=True)
                with torch.amp.autocast("cuda", dtype=torch.float16):
                    logits = model(
                        input_ids=batch["input_ids"].to(device, non_blocking=True),
                        attention_mask=batch["attention_mask"].to(device, non_blocking=True),
                    ).logits
                    loss = F.cross_entropy(logits, batch["labels"].to(device, non_blocking=True))
                scaler.scale(loss).backward()
                scaler.unscale_(opt)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(opt)
                scaler.update()
                sched.step()

        model.eval()
        fold_probs = []
        with torch.no_grad():
            for batch in va_loader:
                with torch.amp.autocast("cuda", dtype=torch.float16):
                    logits = model(
                        input_ids=batch["input_ids"].to(device, non_blocking=True),
                        attention_mask=batch["attention_mask"].to(device, non_blocking=True),
                    ).logits
                fold_probs.append(torch.softmax(logits.float(), dim=-1).cpu().numpy())
        oof_probs[va_idx] = np.concatenate(fold_probs, axis=0)
        print(f"[E12] Fold {fold}/5 complete ({time.time()-t0:.1f}s elapsed)")

    oof_pred = oof_probs.argmax(axis=1)
    oof_conf = oof_probs.max(axis=1)
    suspects = []
    for i in range(len(train_df)):
        if oof_pred[i] != y[i] and oof_conf[i] >= 0.80:
            suspects.append(
                {
                    "train_row_idx": i,
                    "text": texts[i],
                    "given_label": labels[y[i]],
                    "oof_pred_label": labels[oof_pred[i]],
                    "oof_conf": round(float(oof_conf[i]), 4),
                    "given_label_prob": round(float(oof_probs[i, y[i]]), 4),
                }
            )
    suspects.sort(key=lambda r: r["oof_conf"], reverse=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_csv = os.path.join(OUTPUT_DIR, "train_label_noise_candidates.csv")
    pd.DataFrame(suspects).to_csv(out_csv, index=False)
    print(f"[E12] Found {len(suspects)} confident label-noise candidates (>=0.80). Saved to {out_csv}")


if __name__ == "__main__":
    main()

