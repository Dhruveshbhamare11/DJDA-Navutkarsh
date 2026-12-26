# IntentFit — Model Training Report (Person 1)

## 1. Dataset, Cleaning & Split
- **Source:** `PolyAI/banking77` (CC BY 4.0), loaded from the official CSVs in `PolyAI-LDN/task-specific-datasets` (GitHub) because `pyarrow` DLL loading was blocked by Windows Application Control.
- **Raw counts:** `10,003` training messages, `3,080` test messages, `77` intents.
- **Cleaning (applied to training pool only):**
  - Lowercased and stripped punctuation/whitespace (`re.sub(r"\W+", " ", s.lower()).strip()`) for duplicate detection.
  - Removed **`31`** duplicate rows within training.
  - Removed **`25`** training rows that also appeared in the test set, preventing train/test leakage.
  - Cleaned training pool: **`9,947`** messages.
- **Split:** Stratified 90/10 split (`seed=42`) into **`8,952`** training rows and **`995`** validation rows across all `77` intents. `test.csv` (`3,080` rows) was never used for training, tuning, or model selection.

## 2. Training Settings
- **Backbone:** `distilbert/distilbert-base-uncased` (Apache-2.0)
- **Hardware & efficiency:** NVIDIA GeForce RTX 4050 Laptop GPU (6 GB VRAM), `fp16` mixed precision (`torch.amp.autocast`), dynamic batch padding (`DataCollatorWithPadding`, `max_length=128`), batch size `32`, AdamW (`weight_decay=0.01`), linear warmup (10% of steps) + decay, gradient clipping `1.0`, early stopping (`patience=3`) on validation macro-F1.
- **Chosen model (`E6_s44`):** Full fine-tune, `lr=3e-5`, **R-Drop (`alpha=0.7`)**, best at epoch `6` (`2.05 GB` peak VRAM, `4.10 min`).

## 3. Validation Experiments (995 rows)
| ID | Setting | Best Ep | Val Acc | Val Macro-F1 | Peak VRAM | Time |
|---|---|---:|---:|---:|---:|---:|
| E0 | Frozen DistilBERT, lr `1e-3` (baseline) | 10 | 80.90% | 0.8069 | 0.38 GB | 4.37 min |
| E1 | Full fine-tune, lr `3e-5` | 8 | 92.06% | 0.9228 | 1.48 GB | 3.82 min |
| E2 | Full fine-tune, lr `5e-5` | 6 | 92.06% | 0.9228 | 1.48 GB | 2.94 min |
| E3 | `3e-5` + label smoothing `0.1` | 8 | 91.86% | 0.9207 | 1.48 GB | 3.27 min |
| E4 | `3e-5` + LLRD `0.9` | 7 | 91.66% | 0.9198 | 1.48 GB | 3.28 min |
| E5 | `3e-5` + light train augmentation | 9 | 91.96% | 0.9208 | 1.50 GB | 3.40 min |
| E6 | `3e-5` + R-Drop (`0.7`) | 4 | 92.16% | 0.9239 | 2.05 GB | 3.19 min |

**3-seed check (seeds 42, 43, 44):**
- E1 (`lr=3e-5`): `0.9228`, `0.9278`, `0.9231` → **mean Macro-F1 = `0.9246`**
- E6 (`lr=3e-5` + R-Drop `0.7`): `0.9239`, `0.9259`, `0.9267` → **mean Macro-F1 = `0.9255`**

## 4. Calibration & Lane Tuning (Validation Only)
- **Temperature scaling:** `T = 1.0003` (ECE `0.0174` before → `0.0174` after).
- **Conformal shortlist (95% target):** `qhat = 0.868956` (validation coverage `95.28%`, mean shortlist size `1.10`).
- **Recommended cut-offs:** `red_fraud_prob=0.20`, `human_min_top_prob=0.40`, `human_max_shortlist=5`, `auto_desk_conf=0.85`.
  - Validation Harm Score: `0.3849` (E0) → `0.1538` (E6 auto-only) → **`0.1186`** (E6 with lanes).

## 5. Final Test Results (`test.csv`, 3,080 rows)
> **Note:** `test.csv` had previously been evaluated once for `E6_s44` (`92.76%` accuracy, `0.9273` macro-F1, `0.0823` live-lane Harm Score). After adopting **`E7_eps10_s43`** (DistilBERT + `lr=3e-5` + R-Drop `0.7` + FGM `epsilon=1.0`, 3-seed validation macro-F1 mean **`0.9350`** vs. `E6`'s `0.9255`, best seed `43`: `93.57%` val acc / `0.9375` val macro-F1), `test.csv` was evaluated once for `E7_eps10_s43`:

| Model | Accuracy | Macro-F1 | Harm Score (points/msg) |
|---|---:|---:|---:|
| **E0 Baseline (auto-only)** | 80.42% | 0.8030 | 0.3925 |
| **E6_s44 Previous (with live lanes)** | 92.76% | 0.9273 | 0.0823 |
| **E7_eps10_s43 Chosen (auto-only)** | **93.25%** | **0.9324** | 0.0834 |
| **E7_eps10_s43 Chosen (with live backend lanes)** | **93.25%** | **0.9324** | **0.0706** |

- **Test ECE:** `0.0133` before `T=0.9566` → **`0.0090`** after `T`.
- **Test conformal shortlist:** **`95.71%`** coverage (`qhat=0.851428`), average shortlist size **`1.09`**.
- **CPU inference latency (`max_length=128`):** **`9.8 ms`** per message (well under `2,000 ms`).

## 6. Top 10 Most Confused Pairs (Test)
1. `why_verify_identity` → `verify_my_identity` (7)
2. `card_delivery_estimate` → `card_arrival` (5)
3. `balance_not_updated_after_bank_transfer` → `pending_transfer` (4)
4. `declined_transfer` → `declined_card_payment` (4)
5. `pin_blocked` → `change_pin` (4)
6. `card_payment_not_recognised` → `compromised_card` (3)
7. `card_acceptance` → `country_support` (3)
8. `exchange_charge` → `exchange_rate` (3)
9. `top_up_reverted` → `top_up_failed` (3)
10. `top_up_failed` → `top_up_reverted` (3)

## 7. Three Real Mistakes (Test)
1. *"How do I locate my card?"* — True: `card_arrival`, Predicted: `card_linking` (`conf=0.449`). The word "locate" is ambiguous between tracking delivery and finding the card in the app.
2. *"When will I get my card?"* — True: `card_arrival`, Predicted: `card_delivery_estimate` (`conf=0.906`). Both intents ask about card delivery timing and have overlapping training examples.
3. *"The app doesn't show the card I received."* — True: `card_linking`, Predicted: `card_arrival` (`conf=0.551`). Mentions receiving a card, which pulls the model toward `card_arrival`.

## 8. Limits
- **Noisy training labels:** Literature notes ~14% of BANKING77 training labels may be noisy, especially among closely related pairs (`card_arrival` vs `card_delivery_estimate`, `top_up_reverted` vs `top_up_failed`).
- **Single-intent assumption:** The classifier predicts one primary intent per message; messages with two unrelated problems rely on the shortlist/`question` or `human` lane.
- **Prototype scope:** Secret masking uses regex for 4+ digit sequences and card-like patterns; this is a hackathon prototype, not a production banking system.
