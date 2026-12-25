"""Train one DistilBERT experiment on BANKING77 (validation only, never touches test)."""

import argparse
import csv
import json
import os
import random
import time

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from sklearn.metrics import accuracy_score, f1_score
from torch.utils.data import DataLoader, Dataset
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    DataCollatorWithPadding,
    get_linear_schedule_with_warmup,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
CKPT_ROOT = os.path.join(BASE_DIR, "checkpoints")
MODEL_NAME = "distilbert/distilbert-base-uncased"


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


class TokenizedDataset(Dataset):
    """Holds pre-tokenized messages so DataCollatorWithPadding pads each batch dynamically."""

    def __init__(self, texts, labels, tokenizer, max_length=128):
        enc = tokenizer(list(texts), truncation=True, max_length=max_length)
        self.input_ids = enc["input_ids"]
        self.attention_mask = enc["attention_mask"]
        self.labels = list(labels)

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, idx):
        return {
            "input_ids": self.input_ids[idx],
            "attention_mask": self.attention_mask[idx],
            "labels": self.labels[idx],
        }


def augment_texts(texts, seed):
    """Light, meaning-preserving noise on training rows only: typos, dropped words, chat spellings."""
    rng = random.Random(seed)
    chat_map = {
        "please": "pls",
        "you": "u",
        "your": "ur",
        "are": "r",
        "for": "4",
        "to": "2",
        "thanks": "thx",
        "thank": "thx",
        "money": "cash",
        "cannot": "cant",
        "can't": "cant",
        "didn't": "didnt",
        "don't": "dont",
        "haven't": "havent",
    }
    out = []
    for text in texts:
        words = str(text).split()
        # Apply light noise to ~35% of training messages so clean text remains dominant
        if len(words) >= 4 and rng.random() < 0.35:
            op = rng.choice(["typo", "drop", "chat"])
            if op == "typo":
                idx = rng.randrange(len(words))
                w = words[idx]
                if len(w) >= 4 and w.isalpha():
                    pos = rng.randrange(1, len(w) - 1)
                    words[idx] = w[:pos] + w[pos + 1] + w[pos] + w[pos + 2 :]
            elif op == "drop" and len(words) >= 6:
                # Drop a short filler word if present
                fillers = [i for i, w in enumerate(words) if w.lower() in {"the", "a", "an", "just", "please", "actually"}]
                if fillers:
                    words.pop(rng.choice(fillers))
            elif op == "chat":
                words = [chat_map.get(w.lower(), w) if rng.random() < 0.5 else w for w in words]
        out.append(" ".join(words))
    return out


def build_optimizer(model, lr: float, weight_decay: float, llrd: float):
    """Build AdamW optimizer, optionally with layer-wise learning rate decay (LLRD)."""
    if llrd >= 1.0:
        params = [p for p in model.parameters() if p.requires_grad]
        return torch.optim.AdamW(params, lr=lr, weight_decay=weight_decay)

    # DistilBERT has embeddings, 6 transformer layers (0..5), and classifier head
    no_decay = ("bias", "LayerNorm.weight")
    groups = {}

    def add_param(name, param, layer_lr):
        if not param.requires_grad:
            return
        wd = 0.0 if any(nd in name for nd in no_decay) else weight_decay
        key = (round(layer_lr, 12), wd)
        if key not in groups:
            groups[key] = {"params": [], "lr": layer_lr, "weight_decay": wd}
        groups[key]["params"].append(param)

    n_layers = model.config.n_layers  # 6 for distilbert-base-uncased
    for name, param in model.named_parameters():
        if name.startswith("distilbert.embeddings"):
            layer_lr = lr * (llrd ** (n_layers + 1))
        elif name.startswith("distilbert.transformer.layer."):
            layer_idx = int(name.split(".")[3])
            layer_lr = lr * (llrd ** (n_layers - layer_idx))
        else:
            layer_lr = lr
        add_param(name, param, layer_lr)

    return torch.optim.AdamW(list(groups.values()))


@torch.no_grad()
def evaluate_val(model, val_loader, device):
    """Run validation in fp16 and return accuracy and macro-F1."""
    model.eval()
    preds, targets = [], []
    for batch in val_loader:
        input_ids = batch["input_ids"].to(device, non_blocking=True)
        attention_mask = batch["attention_mask"].to(device, non_blocking=True)
        with torch.amp.autocast("cuda", dtype=torch.float16):
            logits = model(input_ids=input_ids, attention_mask=attention_mask).logits
        preds.append(logits.argmax(dim=1).cpu().numpy())
        targets.append(batch["labels"].numpy())
    y_pred = np.concatenate(preds)
    y_true = np.concatenate(targets)
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, average="macro")),
    }


def compute_loss(model, input_ids, attention_mask, labels, label_smoothing: float, rdrop_alpha: float):
    """Compute cross-entropy (with optional label smoothing) and optional R-Drop KL loss."""
    if rdrop_alpha <= 0.0:
        logits = model(input_ids=input_ids, attention_mask=attention_mask).logits
        return F.cross_entropy(logits, labels, label_smoothing=label_smoothing)

    logits1 = model(input_ids=input_ids, attention_mask=attention_mask).logits
    logits2 = model(input_ids=input_ids, attention_mask=attention_mask).logits
    ce = 0.5 * (
        F.cross_entropy(logits1, labels, label_smoothing=label_smoothing)
        + F.cross_entropy(logits2, labels, label_smoothing=label_smoothing)
    )
    p1 = F.log_softmax(logits1, dim=-1)
    p2 = F.log_softmax(logits2, dim=-1)
    q1 = p1.exp()
    q2 = p2.exp()
    kl = 0.5 * (
        F.kl_div(p1, q2, reduction="batchmean") + F.kl_div(p2, q1, reduction="batchmean")
    )
    return ce + rdrop_alpha * kl


def append_experiment_row(row: dict) -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    csv_path = os.path.join(OUTPUT_DIR, "experiments.csv")
    fieldnames = [
        "exp_id", "seed", "freeze", "lr", "batch_size", "grad_accum",
        "label_smoothing", "llrd", "augment", "rdrop_alpha",
        "epochs_run", "best_epoch", "val_accuracy", "val_macro_f1",
        "minutes", "peak_vram_gb", "checkpoint_dir",
    ]
    write_header = not os.path.exists(csv_path)
    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()
        writer.writerow(row)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--exp_id", required=True)
    parser.add_argument("--freeze", action="store_true")
    parser.add_argument("--lr", type=float, default=3e-5)
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch_size", type=int, default=32)
    parser.add_argument("--grad_accum", type=int, default=1)
    parser.add_argument("--patience", type=int, default=3)
    parser.add_argument("--label_smoothing", type=float, default=0.0)
    parser.add_argument("--llrd", type=float, default=1.0)
    parser.add_argument("--augment", action="store_true")
    parser.add_argument("--rdrop_alpha", type=float, default=0.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max_length", type=int, default=128)
    args = parser.parse_args()

    # Never train on CPU silently
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available. Refusing to train on CPU.")
    device = torch.device("cuda")
    print(f"Using GPU: {torch.cuda.get_device_name(0)} | Experiment: {args.exp_id}")

    set_seed(args.seed)

    train_df = pd.read_csv(os.path.join(DATA_DIR, "train_split.csv"))
    val_df = pd.read_csv(os.path.join(DATA_DIR, "val_split.csv"))
    with open(os.path.join(DATA_DIR, "labels.json"), encoding="utf-8") as f:
        labels = json.load(f)

    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    collator = DataCollatorWithPadding(tokenizer=tokenizer)

    val_ds = TokenizedDataset(val_df["text"].tolist(), val_df["label"].tolist(), tokenizer, args.max_length)
    val_loader = DataLoader(val_ds, batch_size=64, shuffle=False, collate_fn=collator, pin_memory=True)

    train_texts_raw = train_df["text"].tolist()
    train_labels = train_df["label"].tolist()
    if not args.augment:
        train_ds = TokenizedDataset(train_texts_raw, train_labels, tokenizer, args.max_length)
        train_loader = DataLoader(
            train_ds, batch_size=args.batch_size, shuffle=True, collate_fn=collator, pin_memory=True
        )

    model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME, num_labels=len(labels)).to(device)
    if args.freeze:
        for p in model.distilbert.parameters():
            p.requires_grad = False

    optimizer = build_optimizer(model, lr=args.lr, weight_decay=0.01, llrd=args.llrd)
    steps_per_epoch = (len(train_df) + args.batch_size - 1) // args.batch_size
    opt_steps = args.epochs * ((steps_per_epoch + args.grad_accum - 1) // args.grad_accum)
    scheduler = get_linear_schedule_with_warmup(optimizer, int(0.1 * opt_steps), opt_steps)
    scaler = torch.amp.GradScaler("cuda")

    ckpt_dir = os.path.join(CKPT_ROOT, args.exp_id)
    os.makedirs(ckpt_dir, exist_ok=True)

    best_f1 = -1.0
    best_acc = 0.0
    best_epoch = 0
    no_improve = 0
    peak_vram_overall = 0.0
    total_start = time.time()
    epochs_run = 0

    for ep in range(1, args.epochs + 1):
        epochs_run = ep
        ep_start = time.time()
        torch.cuda.reset_peak_memory_stats(device)

        if args.augment:
            aug_texts = augment_texts(train_texts_raw, seed=args.seed + ep)
            train_ds = TokenizedDataset(aug_texts, train_labels, tokenizer, args.max_length)
            train_loader = DataLoader(
                train_ds, batch_size=args.batch_size, shuffle=True, collate_fn=collator, pin_memory=True
            )

        model.train()
        optimizer.zero_grad(set_to_none=True)
        total_loss = 0.0

        for step, batch in enumerate(train_loader, start=1):
            input_ids = batch["input_ids"].to(device, non_blocking=True)
            attention_mask = batch["attention_mask"].to(device, non_blocking=True)
            y = batch["labels"].to(device, non_blocking=True)

            with torch.amp.autocast("cuda", dtype=torch.float16):
                loss = compute_loss(model, input_ids, attention_mask, y, args.label_smoothing, args.rdrop_alpha)
                loss = loss / args.grad_accum

            scaler.scale(loss).backward()
            total_loss += loss.item() * args.grad_accum

            if step % args.grad_accum == 0 or step == len(train_loader):
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(
                    [p for p in model.parameters() if p.requires_grad], 1.0
                )
                scaler.step(optimizer)
                scaler.update()
                scheduler.step()
                optimizer.zero_grad(set_to_none=True)

        val_metrics = evaluate_val(model, val_loader, device)
        ep_secs = time.time() - ep_start
        peak_gb = torch.cuda.max_memory_allocated(device) / (1024**3)
        peak_vram_overall = max(peak_vram_overall, peak_gb)
        avg_loss = total_loss / len(train_loader)

        print(
            f"[{args.exp_id}] Epoch {ep:2d}/{args.epochs} | "
            f"time: {ep_secs:5.1f}s | peak_vram: {peak_gb:.2f} GB | "
            f"loss: {avg_loss:.4f} | val_acc: {val_metrics['accuracy']:.4f} | "
            f"val_f1: {val_metrics['macro_f1']:.4f}"
        )

        if val_metrics["macro_f1"] > best_f1:
            best_f1 = val_metrics["macro_f1"]
            best_acc = val_metrics["accuracy"]
            best_epoch = ep
            no_improve = 0
            model.save_pretrained(ckpt_dir)
            tokenizer.save_pretrained(ckpt_dir)
        else:
            no_improve += 1
            if no_improve >= args.patience:
                print(f"[{args.exp_id}] Early stopping at epoch {ep} (best epoch {best_epoch}, val_f1={best_f1:.4f})")
                break

    total_mins = (time.time() - total_start) / 60.0
    print(
        f"[{args.exp_id}] Done in {total_mins:.2f} min | "
        f"Best epoch {best_epoch}: val_acc={best_acc:.4f}, val_macro_f1={best_f1:.4f}, "
        f"peak_vram={peak_vram_overall:.2f} GB | saved to {ckpt_dir}"
    )

    append_experiment_row(
        {
            "exp_id": args.exp_id,
            "seed": args.seed,
            "freeze": args.freeze,
            "lr": args.lr,
            "batch_size": args.batch_size,
            "grad_accum": args.grad_accum,
            "label_smoothing": args.label_smoothing,
            "llrd": args.llrd,
            "augment": args.augment,
            "rdrop_alpha": args.rdrop_alpha,
            "epochs_run": epochs_run,
            "best_epoch": best_epoch,
            "val_accuracy": round(best_acc, 6),
            "val_macro_f1": round(best_f1, 6),
            "minutes": round(total_mins, 3),
            "peak_vram_gb": round(peak_vram_overall, 3),
            "checkpoint_dir": ckpt_dir,
        }
    )


if __name__ == "__main__":
    main()
