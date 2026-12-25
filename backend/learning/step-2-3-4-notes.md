# Steps 2, 3 & 4 Deep Dive: Mock API, CORS, Secret Hider & Lane Engine

This guide explains **everything happening inside Steps 2, 3, and 4** in deep, simple language—with real examples so you can also explain it confidently to hackathon judges.

---

## 1. End-to-End Flow of a Single Request

When a customer types `"Someone stole my card 4111-2222-3333-4444 and PIN 1234"` and clicks **Send**, here is the exact journey inside `backend/`:

```mermaid
flowchart TD
    A["1. Browser sends JSON to POST /route"] --> B["2. schemas.py (RouteRequest)\nTrims spaces, checks 1..500 chars"]
    B -->|"Too long or empty"| B_ERR["Returns HTTP 422 error"]
    B -->|"Valid"| C["3. security.py (mask_secrets)\nReplaces card/PIN/OTP with ****"]
    C --> D["4. mock_data.py (_mock_probabilities)\nScores intents (0.0 to 1.0)"]
    D --> E["5. routing.py (choose_lane)\nChecks 5 rules in strict order"]
    E --> F["6. app.py returns RouteResponse JSON\n(with HelperCard & CORS headers)"]
```

---

## 2. Deep Dive: Step 2 (`schemas.py`, `mock_data.py`, `app.py`)

### Why did we build `mock` mode first?
In a 4-person hackathon, **Person 3 (Frontend)** cannot wait hours for **Person 1** to finish training DistilBERT. By building `mock` mode first:
- Person 3 gets all **6 working endpoints** right away.
- Every endpoint already returns the **exact JSON shape** agreed in `PROJECT.md`.
- Later (in Step 6), we only swap the probability generator—Person 3's frontend code doesn't need to change at all.

### How `schemas.py` protects the server
FastAPI uses **Pydantic** (`BaseModel`) as a strict bouncer at the door:
1. `_validate_message_text()` runs `.strip()` on every incoming `message`.
2. If the message is empty (`"   "`), Pydantic rejects it with **HTTP 422**.
3. If the message is over **500 characters**, Pydantic rejects it with **HTTP 422** (fulfilling the `PROJECT.md` 500-char safety rule).
4. `RouteResponse` and `HelperCard` guarantee that your backend **never** accidentally forgets a field like `urgency` or `desk_confidence`.

### How `mock_data.py` simulates all 4 lanes
Instead of returning one boring static response, `_mock_probabilities()` checks simple keywords:
- `"stolen"`, `"fraud"`, `"scam"`, `"hacked"` → gives `lost_or_stolen_card: 0.72` → triggers **`red`** lane.
- `"unsure"`, `"question"`, `"maybe"` → gives two close scores (`0.44` and `0.39`) → triggers **`question`** lane with 2 buttons.
- `"human"`, `"agent"`, `"help"` → gives low scores (`0.24`, `0.21`, `0.19`) → triggers **`human`** lane.
- Anything else → gives `transfer_not_received_by_recipient: 0.91` → triggers **`auto`** lane.

---

## 3. Deep Dive: Step 3 (`CORSMiddleware` & `StaticFiles` in `app.py`)

### Why is `CORSMiddleware` needed?
By default, web browsers have a security rule called **Same-Origin Policy**:
- If Person 3 opens `frontend/index.html` on port `5500` (or directly from disk as `file://`), and your backend is on `http://127.0.0.1:8000`, the browser **blocks** the request unless the backend replies with **CORS headers** (`Access-Control-Allow-Origin: *`).
- Adding `CORSMiddleware` in `backend/app.py` tells the browser: *"Local frontend requests are allowed."*

### Why mount `frontend/` at `/`?
At the bottom of `app.py`:
```python
_FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
if _FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(_FRONTEND_DIR), html=True), name="frontend")
```
- Notice this is placed **after** all `@app.get` / `@app.post` routes.
- So `/route`, `/health`, etc. are always handled by FastAPI first.
- If `frontend/` exists, visiting `http://127.0.0.1:8000/` serves Person 3's `index.html` automatically—meaning the whole app runs from **one single command** with Wi-Fi off!

---

## 4. Deep Dive: Step 4 (`security.py` & `routing.py`)

### A. Secret Hider (`backend/security.py`)
We never want a customer's card number, PIN, or OTP to appear in `helper_card.message` or get saved to `corrections.csv`.

`mask_secrets(text)` uses two **Regular Expressions (Regex)**:
1. **Card Numbers (`_CARD_PATTERN`):**
   `r"\b(?:\d[ -]*?){13,19}\b"`
   - Finds any sequence of **13 to 19 digits**, even if separated by spaces or dashes (like `4111-2222-3333-4444` or `4111 2222 3333 4444`).
   - Replaces the entire card number with `****`.
2. **PINs, OTPs, CVVs, Passcodes (`_PIN_OTP_PATTERN`):**
   `r"\b(pin|otp|passcode|cvv|security\s*code|verification\s*code)\b([\s:=-]*)\d{3,8}\b"`
   - Finds words like `PIN: 1234` or `OTP 987654` (case-insensitive).
   - Keeps the label (`PIN: `) so the human agent still knows what the customer wrote, but replaces the secret digits with `****` (`PIN: ****`).
   - Why not mask *every* 4-digit number? Because normal amounts like `"I sent 1500 rupees"` or years like `"2026"` are useful context and are NOT secrets!

### B. 8-Desk Mapping (`get_desk` in `backend/routing.py`)
`DESK_RULES` checks the predicted intent name in **exact priority order** (1 through 8). The **first** matching rule wins:
- Example: `lost_or_stolen_card` matches `"lost_or_stolen"` in Rule 1 → **`Fraud and security`** (it does NOT fall down to Rule 8 `Cards`!).
- Example: `card_arrival` matches none of Rules 1–7 → falls into `DEFAULT_DESK` → **`Cards`**.

### C. How `qhat`, `shortlist`, and `choose_lane` Work (With Numbers!)

Suppose `qhat = 0.65`. That means our probability cutoff is:
$$\text{cutoff} = 1 - \text{qhat} = 1 - 0.65 = 0.35$$
Every intent with probability $\ge 0.35$ goes into the **shortlist**.

Now `choose_lane()` checks the **5 rules in strict order**:
1. **`red` (Safety first!):**
   - Triggers if `sum(fraud desk probs) >= 0.20` **OR** any red word (`stolen`, `fraud`, `hacked`, `scam`, `someone used`, `didn't make`, `unauthorised`) appears in the message.
   - *Example:* Even if the model thinks `transfer_timing` is `0.75`, if `compromised_card` is `0.21` ($\ge 0.20$), it goes to **`red`** immediately with `urgency = "high"`.
2. **`human` (Too uncertain):**
   - Triggers if `top_prob < 0.30` **OR** `len(shortlist) > 5`.
   - *Why:* If the model's best guess is under 30% or more than 5 intents look equally likely, asking a 2-button question won't help—send it to a human.
3. **`auto` (Confident):**
   - Triggers if `len(shortlist) <= 1` **OR** `desk_confidence >= 0.90`.
   - *Why:* Either only 1 intent passed the cutoff, OR even if 2 intents are close (like `transfer_timing` `0.50` + `pending_transfer` `0.45`), both belong to the **same desk (`Transfers`)** with `0.95 >= 0.90`, so we can route automatically without bothering the customer!
4. **`question` (2–3 close options):**
   - Triggers if `len(shortlist)` is `2` or `3`.
   - *Why:* We take the top 2 options from the shortlist and show 2 buttons so the customer clarifies with one click.
5. **`human` (Fallback):**
   - Catches anything else (e.g., shortlist of 4 or 5).

---

## 5. What Every Test Proves (15/15 Passing)

- **`test_mock_api.py` (9 tests):**
  - Confirms all 6 URLs are registered on `app`.
  - Confirms `/health` returns `{"mode": "mock"}`.
  - Confirms `/intents`, `/answer`, `/feedback`, and `/rushhour` match the `PROJECT.md` JSON keys.
  - Confirms `/route` exercises all 4 lanes (`red`, `question`, `human`, `auto`), masks card numbers in `helper_card.message`, and blocks empty or `> 500` character inputs.
- **`test_routing_and_security.py` (6 tests):**
  - Confirms `mask_secrets` hides card numbers (`4111-...`), `PIN: 1234`, and `OTP 987654`.
  - Confirms `get_desk` maps intents to all 8 desks accurately.
  - Confirms each of the 5 lane rules triggers under the exact mathematical conditions from `PROJECT.md`.
  - Confirms `CORSMiddleware` is active on the FastAPI app.
