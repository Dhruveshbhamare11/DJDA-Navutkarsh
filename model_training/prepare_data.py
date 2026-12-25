"""Prepare BANKING77 dataset: load, deduplicate, remove train/test overlap, and split 90/10."""

import json
import os
import re
import urllib.request
import pandas as pd
from sklearn.model_selection import train_test_split

SEED = 42
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
GITHUB_BASE = (
    "https://raw.githubusercontent.com/PolyAI-LDN/"
    "task-specific-datasets/master/banking_data"
)


def norm(text: str) -> str:
    """Lowercase and strip punctuation/extra spaces for duplicate detection."""
    return re.sub(r"\W+", " ", str(text).lower()).strip()


def load_banking77():
    """Try Hugging Face datasets loader first; fall back to official GitHub CSVs."""
    try:
        from datasets import load_dataset

        ds = load_dataset("PolyAI/banking77", revision="refs/convert/parquet")
        names = ds["train"].features["label"].names
        return ds["train"].to_pandas(), ds["test"].to_pandas(), names
    except Exception as exc:
        print("Starter loader failed with error:")
        print(f"{type(exc).__name__}: {exc}")
        print("\nFalling back to official CSV files from PolyAI-LDN/task-specific-datasets...")

    os.makedirs(DATA_DIR, exist_ok=True)
    for split in ("train", "test"):
        dest = os.path.join(DATA_DIR, f"raw_{split}.csv")
        if not os.path.exists(dest):
            url = f"{GITHUB_BASE}/{split}.csv"
            print(f"Downloading {url} -> {dest}")
            urllib.request.urlretrieve(url, dest)

    tr = pd.read_csv(os.path.join(DATA_DIR, "raw_train.csv"))
    te = pd.read_csv(os.path.join(DATA_DIR, "raw_test.csv"))
    names = sorted(tr["category"].unique().tolist())
    label_map = {name: idx for idx, name in enumerate(names)}
    for df in (tr, te):
        df["label"] = df["category"].map(label_map)
    return tr[["text", "label", "category"]], te[["text", "label", "category"]], names


def main():
    """Run data loading, deduplication, overlap removal, and stratified 90/10 split."""
    try:
        # Ensure output data directory exists before writing CSV splits.
        os.makedirs(DATA_DIR, exist_ok=True)
        full, test, names = load_banking77()
        print(f"\nRaw counts -> train: {len(full)}, test: {len(test)}, intents: {len(names)}")

        # Normalize text before deduplicating so casing/punctuation variants match.
        full = full.assign(k=full["text"].map(norm))
        before_dedup = len(full)
        full = full.drop_duplicates("k")
        dedup_removed = before_dedup - len(full)

        # Remove training rows that also appear in test to prevent data leakage.
        test_keys = set(test["text"].map(norm))
        before_overlap = len(full)
        full = full[~full["k"].isin(test_keys)].drop(columns="k").reset_index(drop=True)
        overlap_removed = before_overlap - len(full)

        print(f"Removed {dedup_removed} duplicate rows from train")
        print(f"Removed {overlap_removed} train rows that also appear in test")
        print(f"Cleaned train pool: {len(full)} rows")

        # Stratified 90/10 split with fixed seed 42 preserves all 77 intent ratios.
        train_df, val_df = train_test_split(
            full, test_size=0.1, stratify=full["label"], random_state=SEED
        )
        train_df = train_df.reset_index(drop=True)
        val_df = val_df.reset_index(drop=True)

        # Save cleaned splits and ordered label list for training and evaluation.
        train_df.to_csv(os.path.join(DATA_DIR, "train_split.csv"), index=False)
        val_df.to_csv(os.path.join(DATA_DIR, "val_split.csv"), index=False)
        test.to_csv(os.path.join(DATA_DIR, "test.csv"), index=False)
        with open(os.path.join(DATA_DIR, "labels.json"), "w", encoding="utf-8") as f:
            json.dump(names, f, indent=2)
    except Exception as exc:
        # Surface exact data-preparation failure instead of writing partial splits.
        raise RuntimeError(f"Failed to prepare BANKING77 splits: {exc}") from exc

    print(f"\nSaved splits to {DATA_DIR}:")
    print(f"  train_split.csv : {len(train_df)} rows ({train_df['label'].nunique()} intents)")
    print(f"  val_split.csv   : {len(val_df)} rows ({val_df['label'].nunique()} intents)")
    print(f"  test.csv        : {len(test)} rows ({test['label'].nunique()} intents)")

    # Report message lengths (words and characters)
    for name, df in [("train", train_df), ("val", val_df), ("test", test)]:
        words = df["text"].astype(str).str.split().str.len()
        chars = df["text"].astype(str).str.len()
        print(
            f"  {name:5s} words: min={words.min()}, mean={words.mean():.1f}, "
            f"p95={words.quantile(0.95):.0f}, max={words.max()} | "
            f"chars: min={chars.min()}, mean={chars.mean():.1f}, max={chars.max()}"
        )

    # Report class balance in train
    counts = train_df["label"].value_counts()
    print(f"  train class counts: min={counts.min()}, median={counts.median():.0f}, max={counts.max()}")


if __name__ == "__main__":
    main()
