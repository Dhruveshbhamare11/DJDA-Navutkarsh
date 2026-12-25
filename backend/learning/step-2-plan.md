# Step 2 Implementation Plan: Mock FastAPI Server

This plan explains **what we are building in Step 2**, **why each file exists**, and **how we will test it** before writing any code.

---

## 1. Goal of Step 2

Build a working FastAPI server in `backend/` with **all 6 API contract endpoints** returning **sample (`mock`) data**, so Person 3 (Frontend) can connect the UI immediately without waiting for Person 1's AI model.

```mermaid
flowchart LR
    FE["Frontend (Person 3)"] -->|"POST /route, /answer, /feedback\nGET /intents, /rushhour, /health"| APP["backend/app.py (FastAPI)"]
    APP -->|"Validates inputs & outputs"| SCH["backend/schemas.py"]
    APP -->|"Gets sample responses"| MOCK["backend/mock_data.py"]
    TEST["backend/tests/test_mock_api.py"] -->|"Verifies all 6 endpoints"| APP
```

---

## 2. Files to Create (Inside `backend/`)

### 1. `backend/schemas.py` — *Input & Output Blueprints*
- Uses **Pydantic** to define the exact JSON shapes from `PROJECT.md`:
  - `RouteRequest`: `message` (max 500 chars) + optional `auto_threshold`
  - `AnswerRequest`: `message` (max 500 chars) + `intent`
  - `FeedbackRequest`: `message` (max 500 chars) + `correct_intent`
  - `RouteResponse`: `lane`, `intent`, `desk`, `reply`, `options`, `helper_card`
  - `HelperCard`: `message` (masked), `top3`, `shortlist_size`, `desk_confidence`, `urgency`, `reason`
- Automatically rejects empty messages or messages longer than **500 characters**.

### 2. `backend/mock_data.py` — *Sample Data for Every UI State*
- **`SAMPLE_INTENTS`:** Sample `{intent, desk}` pairs for `GET /intents`.
- **`SAMPLE_RUSHHOUR`:** Sample replay rows (`message`, `true_desk`, `baseline`, `ours`) for `GET /rushhour`.
- **Smart Mock Router:** Checks simple trigger words in the incoming message so Person 3 can test **all 4 lanes** right away:
  - Contains `"stolen"`, `"fraud"`, or `"scam"` -> returns **`red`** lane (`urgency: "high"`)
  - Contains `"unsure"` or `"question"` -> returns **`question`** lane with 2 clickable `options`
  - Contains `"human"` -> returns **`human`** lane
  - Anything else -> returns **`auto`** lane

### 3. `backend/app.py` — *The FastAPI Server*
Implements all **6 API contract endpoints**:

| Endpoint | Method | What It Does in Step 2 (`mock` mode) |
|---|---|---|
| `/health` | `GET` | Returns `{"mode": "mock"}` |
| `/intents` | `GET` | Returns sample list of `{intent, desk}` |
| `/route` | `POST` | Validates `message` (<= 500 chars) and returns a sample `RouteResponse` |
| `/answer` | `POST` | Takes `message` + chosen `intent`, returns final `RouteResponse` |
| `/feedback` | `POST` | Takes `message` + `correct_intent`, returns `{"status": "saved"}` |
| `/rushhour` | `GET` | Returns sample replay rows with `baseline` and `ours` points |

Also includes `try/except` error handling and clear docstrings/comments.

### 4. `backend/tests/test_mock_api.py` — *Automated Verification*
- Tests all 6 endpoints and checks:
  - Status codes (`200 OK` for valid requests, `422` for messages > 500 chars).
  - Required fields in `RouteResponse`, `helper_card`, `/intents`, `/rushhour`, and `/health`.
  - All 4 lanes (`red`, `question`, `human`, `auto`) work as expected.

---

## 3. How We Will Verify Step 2
1. Run `backend/tests/test_mock_api.py` and confirm every test passes.
2. Start `uvicorn backend.app:app` locally and test `/health` and `/route` on `localhost`.

---

## 4. What Comes After Step 2
- **Step 3:** Add CORS (or serve `frontend/`) so Person 3's browser UI can call `localhost:8000`.
- **Step 4:** Replace mock desk/lane/masking with the real **Secret Hider**, **8-Desk Map**, and **5-Step Lane Rules**.

