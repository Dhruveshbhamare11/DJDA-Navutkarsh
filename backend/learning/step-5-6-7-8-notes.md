# Steps 5, 6, 7 & 8 Deep Dive: Replies, Model Loader, Feedback CSV & Harm Score

This guide explains **everything built in Steps 5–8** in deep, simple language—with real examples so you understand how every file works and can answer judges' questions easily.

---

## 1. How Steps 5–8 Plug Into `app.py`

```mermaid
flowchart TD
    Start["Server Starts (uvicorn backend.app:app)"] --> L1["RepliesStore() reads testing/replies.json"]
    Start --> L2{"Does backend/model/config.json exist?"}
    L2 -->|"No"| M_MOCK["predictor.mode = 'mock'\nUses sample probabilities"]
    L2 -->|"Yes"| M_REAL["predictor.mode = 'model'\nLoads DistilBERT once (local_files_only=True)"]

    REQ["POST /route"] --> MASK["mask_secrets() -> ****"]
    MASK --> PRED["predictor.predict_probs()"]
    PRED --> LANE["choose_lane() -> red / human / auto / question"]
    LANE --> REP["replies_store.get_reply() & get_question_label()"]

    FB["POST /feedback"] --> MASK2["mask_secrets() -> ****"]
    MASK2 --> CSV["storage.py appends to corrections.csv"]

    RUSH["GET /rushhour"] --> RCSV["harm_score.py reads rush_hour.csv"]
    RCSV --> SCORE["Masks message + calculates Harm Score points"]
```

---

## 2. Deep Dive: Step 5 (`backend/replies_loader.py`)

### Why do we load replies from `testing/replies.json` instead of hardcoding them?
- **Separation of work:** **Person 4** checks all 77 intents and writes calm, empathetic replies and clear 2-button labels. **Person 2 (you)** shouldn't have to edit Python code every time Person 4 improves a sentence.
- **Safety rule:** In fintech, an AI must **never** promise *"You will get your refund in 24 hours"* because that creates legal/financial liability. Pre-written human-reviewed replies keep every response safe.

### How `RepliesStore` works
1. On startup, `RepliesStore` checks `testing/replies.json`.
2. It supports both nested format (`{"replies": {...}, "questions": {...}}`) and flat format (`{intent: {"reply": ..., "label": ...}}`), so whichever structure Person 4 uses, it works without breaking.
3. If `replies.json` is missing or an intent isn't listed yet, `get_reply()` falls back to a safe caring message (tagged `[SAMPLE]` while in mock mode) and `get_question_label()` turns `topping_up_by_card` into `"Topping up by card"`.

---

## 3. Deep Dive: Step 6 (`backend/predictor.py`)

### What happens when Person 1 hands you `model/` on a USB drive?
You copy the folder into `backend/model/` (never commit it to Git—`backend/.gitignore` already blocks it) and restart `uvicorn`. Everything switches from `mock` to `model` **automatically**:

1. **Startup Check (`_load_if_available`):**
   - Looks for `backend/model/config.json`.
   - If missing → stays in `mode = "mock"` so the server never crashes during development.
   - If found → loads `AutoTokenizer` and `AutoModelForSequenceClassification` **once** into memory with `local_files_only=True`.
   - Calls `self.model.eval()` so DistilBERT runs in prediction mode (disables training-only layers like dropout).
2. **Calibration (`_load_calibration`):**
   - Checks `backend/model/calibration.json` or `metrics.json` for Person 1's tuned `qhat` value (defaults to `0.65` if not present).
3. **Real Inference (`predict_probs`):**
   - Tokenizes the masked message (`max_length=128`, `truncation=True`).
   - Runs the model inside `with torch.no_grad():` so PyTorch doesn't waste RAM tracking gradients.
   - Applies `torch.softmax(logits, dim=-1)` to turn raw numbers into 77 probabilities that add up to `1.0`.
   - Maps each index (`0..76`) back to its intent name using `model.config.id2label`.
4. **`/intents` & `/health`:**
   - `/health` automatically returns `{"mode": "model"}`.
   - `/intents` automatically returns all 77 real intents and their mapped desks.

---

## 4. Deep Dive: Step 7 (`backend/storage.py`)

### How "Fool My Bot" (`POST /feedback`) stays safe
When an agent or judge corrects a wrong prediction, they send `message` and `correct_intent` to `POST /feedback`.
1. `save_masked_feedback()` calls `mask_secrets(message)` **first**—before any file is opened.
2. If `backend/corrections.csv` does not exist yet, it writes the header row: `timestamp,message,correct_intent`.
3. It appends `[UTC timestamp, masked_message, correct_intent]`.
4. **Why this matters:** Even if a customer typed a 16-digit card number and PIN, **only `****` is ever written to disk**.

---

## 5. Deep Dive: Step 8 (`backend/harm_score.py`)

### Why does Harm Score exist?
Normal accuracy treats every mistake equally. In banking, **missing fraud** is 10× worse than **asking a human to double-check**.

`compute_harm_points()` scores every message in `rush_hour.csv` (lower score = better):

| Scenario | Example | Points |
|---|---|---:|
| **Missed Fraud** | True desk is `Fraud and security`, but `ours` didn't pick `red` (or `baseline` didn't pick `Fraud and security`) | **10.0** |
| **Bad Question** | `lane == "question"`, but the true intent wasn't in the 2 buttons | **3.5** |
| **Wrong Auto-Route** | `lane == "auto"` (or `baseline`), sent to the wrong desk | **3.0** |
| **Human / False Red** | Not fraud, but sent to `human` or `red` (costs agent time, zero customer harm) | **1.0** |
| **Good Question** | `lane == "question"`, and the true intent **is** one of the 2 buttons | **0.5** |
| **Perfect Route** | `lane == "auto"` on the right desk, OR `lane == "red"` on real fraud | **0.0** |

### Why `ours` beats `baseline`
- **Baseline** has no lanes—it auto-routes everything. If it misses fraud, it gets **10.0** points; if it picks the wrong desk, it gets **3.0** points.
- **Ours** catches fraud with `red` (**0.0** pts), asks a quick question when torn between 2 options (**0.5** pts), and escalates uncertain messages to `human` (**1.0** pt instead of **3.0**).

---

## 6. What the 5 New Tests in `test_steps_5_to_8.py` Verify

1. `test_replies_store_loads_json_and_falls_back`: Confirms `replies.json` overrides default replies/labels and falls back cleanly for unknown intents.
2. `test_predictor_defaults_to_mock_when_model_dir_missing`: Confirms missing `model/` safely keeps `mode == "mock"`.
3. `test_save_masked_feedback_never_writes_raw_secrets`: Confirms card numbers (`4111...`) and `PIN 1234` never appear in `corrections.csv`.
4. `test_compute_harm_points_all_rules`: Verifies every Harm Score weight (`10.0`, `3.5`, `3.0`, `1.0`, `0.5`, `0.0`).
5. `test_load_rushhour_from_csv_masks_and_scores`: Confirms `rush_hour.csv` rows are masked and scored for both `baseline` and `ours`.

---

## 7. Core Terms Explained Simply

| Term | Simple Meaning |
|---|---|
| **`local_files_only=True`** | Forces Hugging Face `transformers` to read `backend/model/` strictly from your laptop's disk—never from the internet (proves the app works with Wi-Fi off). |
| **`model.eval()`** | Switches PyTorch from training mode to prediction mode so answers are deterministic and consistent. |
| **`torch.no_grad()`** | Tells PyTorch *"we are only predicting, not training"*, which saves memory and makes CPU inference faster. |
| **`logits` vs `softmax`** | **Logits** are raw unscaled numbers output by the neural network (can be negative or > 1). **Softmax** turns them into clean probabilities between `0.0` and `1.0` that sum to `1.0`. |
| **`id2label`** | A dictionary inside `model/config.json` mapping class numbers (`0, 1, ..., 76`) to readable intent names (`card_arrival`, `lost_or_stolen_card`, etc.). |
| **`calibration.json` (`qhat`)** | A file from Person 1 storing the tuned `qhat` cutoff used to decide which intents enter the shortlist. |
| **`csv.DictReader`** | Python's built-in CSV reader that lets us access columns by name (like `rec["true_desk"]`) instead of fragile column numbers. |
| **Baseline vs Ours** | **Baseline** = raw model that auto-routes every message blindly. **Ours** = same model + `qhat` shortlist + 5-step safety lanes. |
