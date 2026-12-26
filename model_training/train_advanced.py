"""Advanced validation-only experiments on top of E6 (FGM, SupCon, Top-3 Avg, Chat Aug)."""

import argparse
import copy
import json
import os
import random
import time

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.metrics import accuracy_score, f1_score
from torch.utils.data import DataLoader
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    DataCollatorWithPadding,
    get_linear_schedule_with_warmup,
)

from train import BASE_DIR, DATA_DIR, CKPT_ROOT, MODEL_NAME, TokenizedDataset, append_experiment_row, set_seed

GREETINGS = ("hi", "hello sir", "pls help", "hi team")
CLOSINGS = ("thanks", "please help", "pls check", "thank you")


def chat_augment_texts(texts, seed: int, is_val: bool = False):
    """Add random greeting/closing, lowercase, dropped apostrophes, and small typos."""
    rng = random.Random(seed)
    out = []
    for text in texts:
        s = str(text)
        prob = 0.5 if is_val else 0.45
        if rng.random() < prob:
            if rng.random() < 0.6:
                s = s.lower()
            if rng.random() < 0.5:
                s = s.replace("'", "")
            words = s.split()
            if len(words) >= 4 and rng.random() < 0.4:
                idx = rng.randrange(len(words))
                w = words[idx]
                if len(w) >= 4 and w.isalpha():
                    pos = rng.randrange(1, len(w) - 1)
                    words[idx] = w[:pos] + w[pos + 1] + w[pos] + w[pos + 2 :]
            s = " ".join(words)
            if rng.random() < 0.35:
                s = f"{rng.choice(GREETINGS)} {s}"
            if rng.random() < 0.30:
                s = f"{s} {rng.choice(CLOSINGS)}"
        out.append(s)
    return out


class SupConHead(nn.Module):
    """Projection head used only during training for supervised contrastive loss."""

    def __init__(self, hidden_size: int = 768, proj_dim: int = 128) -> None:
        super().__init__()
        self.proj = nn.Sequential(
            nn.Linear(hidden_size, hidden_size),
            nn.ReLU(),
            nn.Linear(hidden_size, proj_dim),
        )

    def forward(self, cls_repr: torch.Tensor) -> torch.Tensor:
        return F.normalize(self.proj(cls_repr), dim=-1)


def supcon_loss(features: torch.Tensor, labels: torch.Tensor, temperature: float = 0.1) -> torch.Tensor:
    """Compute supervised contrastive loss over a batch of L2-normalized embeddings."""
    sim = torch.matmul(features, features.T) / temperature
    n = labels.shape[0]
    mask_self = torch.eye(n, dtype=torch.bool, device=labels.device)
    pos_mask = (labels.unsqueeze(0) == labels.unsqueeze(1)) & (~mask_self)
    sim = sim - sim.max(dim=1, keepdim=True).values.detach()
    exp_sim = torch.exp(sim) * (~mask_self)
    log_prob = sim - torch.log(exp_sim.sum(dim=1, keepdim=True) + 1e-8)
    pos_per_row = pos_mask.sum(dim=1)
    valid = pos_per_row > 0
    if not valid.any():
        return features.sum() * 0.0
    mean_log_prob_pos = (pos_mask * log_prob).sum(dim=1)[valid] / pos_per_row[valid]
    return -mean_log_prob_pos.mean()


@torch.no_grad()
def eval_loader(model, loader, device):
    """Evaluate accuracy and macro-F1 on a DataLoader."""
    model.eval()
    preds, targets = [], []
    for batch in loader:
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


def forward_rdrop_and_supcon(model, sup_head, input_ids, attention_mask, labels, rdrop_alpha, supcon_weight, supcon_temp):
    """Run two stochastic passes for R-Drop + optional SupCon loss."""
    out1 = model(input_ids=input_ids, attention_mask=attention_mask, output_hidden_states=(supcon_weight > 0))
    out2 = model(input_ids=input_ids, attention_mask=attention_mask, output_hidden_states=False)
    ce = 0.5 * (F.cross_entropy(out1.logits, labels) + F.cross_entropy(out2.logits, labels))
    p1 = F.log_softmax(out1.logits, dim=-1)
    p2 = F.log_softmax(out2.logits, dim=-1)
    kl = 0.5 * (F.kl_div(p1, p2.exp(), reduction="batchmean") + F.kl_div(p2, p1.exp(), reduction="batchmean"))
    loss = ce + rdrop_alpha * kl
    if supcon_weight > 0 and sup_head is not None:
        cls_hidden = out1.hidden_states[-1][:, 0, :]
        feats = sup_head(cls_hidden)
        loss = loss + supcon_weight * supcon_loss(feats, labels, supcon_temp)
    return loss


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--exp_id", required=True)
    parser.add_argument("--lr", type=float, default=3e-5)
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch_size", type=int, default=32)
    parser.add_argument("--rdrop_alpha", type=float, default=0.7)
    parser.add_argument("--fgm_eps", type=float, default=0.0)
    parser.add_argument("--supcon_weight", type=float, default=0.0)
    parser.add_argument("--supcon_temp", type=float, default=0.1)
    parser.add_argument("--avg_top_k", type=int, default=1)
    parser.add_argument("--chat_aug", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available. Refusing to train on CPU.")
    device = torch.device("cuda")
    set_seed(args.seed)

    train_df = pd.read_csv(os.path.join(DATA_DIR, "train_split.csv"))
    val_df = pd.read_csv(os.path.join(DATA_DIR, "val_split.csv"))
    with open(os.path.join(DATA_DIR, "labels.json"), encoding="utf-8") as f:
        labels = json.load(f)

    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    collator = DataCollatorWithPadding(tokenizer=tokenizer)

    val_texts = val_df["text"].tolist()
    val_labels = val_df["label"].tolist()
    val_ds = TokenizedDataset(val_texts, val_labels, tokenizer, 128)
    val_loader = DataLoader(val_ds, batch_size=64, shuffle=False, collate_fn=collator, pin_memory=True)

    noisy_val_texts = chat_augment_texts(val_texts, seed=999, is_val=True)
    noisy_val_ds = TokenizedDataset(noisy_val_texts, val_labels, tokenizer, 128)
    noisy_val_loader = DataLoader(noisy_val_ds, batch_size=64, shuffle=False, collate_fn=collator, pin_memory=True)

    train_texts = train_df["text"].tolist()
    train_labels = train_df["label"].tolist()
    if not args.chat_aug:
        train_ds = TokenizedDataset(train_texts, train_labels, tokenizer, 128)
        train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, collate_fn=collator, pin_memory=True)

    model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME, num_labels=len(labels)).to(device)
    sup_head = SupConHead().to(device) if args.supcon_weight > 0 else None
    params = list(model.parameters()) + (list(sup_head.parameters()) if sup_head else [])
    optimizer = torch.optim.AdamW(params, lr=args.lr, weight_decay=0.01)
    steps_per_epoch = (len(train_df) + args.batch_size - 1) // args.batch_size
    opt_steps = args.epochs * steps_per_epoch
    scheduler = get_linear_schedule_with_warmup(optimizer, int(0.1 * opt_steps), opt_steps)
    scaler = torch.amp.GradScaler("cuda")

    ckpt_dir = os.path.join(CKPT_ROOT, args.exp_id)
    os.makedirs(ckpt_dir, exist_ok=True)
    best_f1, best_acc, best_epoch, no_improve = -1.0, 0.0, 0, 0
    top_k_states = []
    peak_vram = 0.0
    t0 = time.time()

    emb_param = model.distilbert.embeddings.word_embeddings.weight
    for ep in range(1, args.epochs + 1):
        ep_t0 = time.time()
        torch.cuda.reset_peak_memory_stats(device)
        if args.chat_aug:
            aug = chat_augment_texts(train_texts, seed=args.seed * 100 + ep, is_val=False)
            train_ds = TokenizedDataset(aug, train_labels, tokenizer, 128)
            train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, collate_fn=collator, pin_memory=True)

        model.train()
        if sup_head:
            sup_head.train()
        for batch in train_loader:
            input_ids = batch["input_ids"].to(device, non_blocking=True)
            attention_mask = batch["attention_mask"].to(device, non_blocking=True)
            y = batch["labels"].to(device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)

            with torch.amp.autocast("cuda", dtype=torch.float16):
                loss = forward_rdrop_and_supcon(
                    model, sup_head, input_ids, attention_mask, y, args.rdrop_alpha, args.supcon_weight, args.supcon_temp
                )
            scaler.scale(loss).backward()

            if args.fgm_eps > 0 and emb_param.grad is not None:
                # FGM adversarial perturbation on word embeddings only.
                grad_norm = torch.norm(emb_param.grad)
                if grad_norm > 0:
                    r_at = args.fgm_eps * emb_param.grad / (grad_norm + 1e-8)
                    with torch.no_grad():
                        emb_param.add_(r_at)
                    with torch.amp.autocast("cuda", dtype=torch.float16):
                        loss_adv = forward_rdrop_and_supcon(
                            model, sup_head, input_ids, attention_mask, y, args.rdrop_alpha, 0.0, args.supcon_temp
                        )
                    scaler.scale(loss_adv).backward()
                    with torch.no_grad():
                        emb_param.sub_(r_at)

            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(params, 1.0)
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()

        clean_m = eval_loader(model, val_loader, device)
        noisy_m = eval_loader(model, noisy_val_loader, device) if args.chat_aug else None
        peak_gb = torch.cuda.max_memory_allocated(device) / (1024**3)
        peak_vram = max(peak_vram, peak_gb)
        extra = f" | noisy_f1: {noisy_m['macro_f1']:.4f}" if noisy_m else ""
        print(
            f"[{args.exp_id}] Ep {ep:2d}/{args.epochs} | {time.time()-ep_t0:4.1f}s | "
            f"VRAM {peak_gb:.2f}GB | val_acc={clean_m['accuracy']:.4f} val_f1={clean_m['macro_f1']:.4f}{extra}"
        )

        if args.avg_top_k > 1:
            state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            top_k_states.append((clean_m["macro_f1"], state))
            top_k_states.sort(key=lambda x: x[0], reverse=True)
            top_k_states = top_k_states[: args.avg_top_k]

        if clean_m["macro_f1"] > best_f1:
            best_f1, best_acc, best_epoch, no_improve = clean_m["macro_f1"], clean_m["accuracy"], ep, 0
            model.save_pretrained(ckpt_dir)
            tokenizer.save_pretrained(ckpt_dir)
        else:
            no_improve += 1
            if no_improve >= 3:
                break

    if args.avg_top_k > 1 and len(top_k_states) >= 2:
        avg_state = copy.deepcopy(top_k_states[0][1])
        for key in avg_state:
            avg_state[key] = sum(s[1][key].float() for s in top_k_states) / len(top_k_states)
        model.load_state_dict({k: v.to(device) for k, v in avg_state.items()})
        avg_m = eval_loader(model, val_loader, device)
        print(f"[{args.exp_id}] Top-{len(top_k_states)} avg: val_acc={avg_m['accuracy']:.4f} val_f1={avg_m['macro_f1']:.4f}")
        if avg_m["macro_f1"] > best_f1:
            best_f1, best_acc = avg_m["macro_f1"], avg_m["accuracy"]
        model.save_pretrained(ckpt_dir)
        tokenizer.save_pretrained(ckpt_dir)

    mins = (time.time() - t0) / 60.0
    append_experiment_row(
        {
            "exp_id": args.exp_id,
            "seed": args.seed,
            "freeze": False,
            "lr": args.lr,
            "batch_size": args.batch_size,
            "grad_accum": 1,
            "label_smoothing": 0.0,
            "llrd": 1.0,
            "augment": args.chat_aug,
            "rdrop_alpha": args.rdrop_alpha,
            "epochs_run": ep,
            "best_epoch": best_epoch,
            "val_accuracy": round(best_acc, 6),
            "val_macro_f1": round(best_f1, 6),
            "minutes": round(mins, 3),
            "peak_vram_gb": round(peak_vram, 3),
            "checkpoint_dir": ckpt_dir,
        }
    )


if __name__ == "__main__":
    main()

