# Person 4 — App Bug Log

| # | What was typed / tested | What happened (before fix) | What was expected | Status |
|---|---|---|---|---|
| 1 | Opened Overview & Control Room with live backend | UI displayed hard-coded `SAMPLE_MODEL_REPORT` (`71.4%` baseline, `91.8%` F1, `38 ms` CPU) and `"SAMPLE"` label | Display real measured numbers from `metrics.json` (`80.4%` baseline, `92.7%` F1, `9.3 ms` CPU) and `"MEASURED"` when live | **FIXED** (`sampleData.js`, `HeroOverview.jsx`) |
| 2 | Typed `"No fraud here, I just forgot my PIN"` | Triggered `RED ALERT` because `"fraud"` matched keyword list | Recognise negation (`"no fraud"`) and route to `Account and identity` (`auto`) | **FIXED** (`backend/routing.py`) |
| 3 | Typed `"What is the weather in Mumbai today?"` (off-topic) | Auto-routed to `Cards` with `0.42` confidence because shortlist size was `1` | Route low-confidence off-topic messages to `human` review | **FIXED** (`backend/routing.py` `top_prob >= 0.60` guard) |
| 4 | Sent unknown intent `"not_a_real_intent"` to `/answer` and `/feedback` | Returned `200 OK` and saved unknown label | Reject unknown intents with `422` validation error | **FIXED** (`backend/app.py`) |
| 5 | Checked Control Room Rush Hour replay | Loaded `SAMPLE_RUSHHOUR` until `backend/data/rush_hour.csv` & `lane`/`desk` columns were wired | Load all `3,080` real test rows (`257.5 / 1209.0` Harm Score) | **FIXED** (`backend/harm_score.py`) |
| 6 | Checked `ControlRoomView` full-page rendering | Renders all `3,080` Rush Hour rows in DOM without pagination | Paginate or virtualize list (minor, non-blocking) | **OPEN (Low)** |
