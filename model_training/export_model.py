"""Step 4: Copy final fine-tuned model weights, tokenizer, and router.json into backend/model/."""

import argparse
import os
import shutil

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BASE_DIR)
BACKEND_MODEL_DIR = os.path.join(ROOT_DIR, "backend", "model")
BACKEND_DATA_DIR = os.path.join(ROOT_DIR, "backend", "data")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")

MODEL_FILES = (
    "config.json",
    "model.safetensors",
    "tokenizer.json",
    "tokenizer_config.json",
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model_dir", required=True)
    parser.add_argument("--router_json", default=os.path.join(OUTPUT_DIR, "router.json"))
    args = parser.parse_args()

    os.makedirs(BACKEND_MODEL_DIR, exist_ok=True)
    os.makedirs(BACKEND_DATA_DIR, exist_ok=True)

    for fname in MODEL_FILES:
        src = os.path.join(args.model_dir, fname)
        if not os.path.isfile(src):
            raise FileNotFoundError(f"Missing required model artifact: {src}")
        shutil.copy2(src, os.path.join(BACKEND_MODEL_DIR, fname))

    shutil.copy2(args.router_json, os.path.join(BACKEND_MODEL_DIR, "router.json"))

    val_pred_src = os.path.join(OUTPUT_DIR, "val_predictions.csv")
    if os.path.isfile(val_pred_src):
        shutil.copy2(val_pred_src, os.path.join(BACKEND_DATA_DIR, "val_predictions.csv"))

    print(f"Exported {args.model_dir} + router.json -> {BACKEND_MODEL_DIR}")


if __name__ == "__main__":
    main()
