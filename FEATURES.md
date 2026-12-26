# IntentFit — Features Guide (Plain English)

## One-Page Summary
**IntentFit** is a fintech customer-support router. Instead of letting a model guess blindly, it pairs a fine-tuned DistilBERT classifier (`77` banking intents, `92.76%` test accuracy) with **4 safety lanes** (`Red Alert`, `One Question`, `Auto Routed`, `Human Review`), **Safe Mode**, a **Hinglish/Hindi guard**, an **RBI Protection Clock**, and **Control Room** analytics.

- **Headline result:** Cuts Harm Score by **79%** (`0.3925` baseline → `0.0823` per message with live lanes) at **`12.5 ms`** median CPU latency.
- **Add-on features:** See [FEATURES_VOICE_UPLOAD_LANGUAGE.md](FEATURES_VOICE_UPLOAD_LANGUAGE.md) for **File Upload**, **Voice Input**, and **Multilingual (EN/HI/MR)**.
- **Team owners:** **Dhruvesh** (Model), **Dipak** (Backend), **Jay** (Frontend), **Aditya** (Testing & Slides).

```mermaid
flowchart TD
  U["Customer Message"] --> M["Mask Secrets (****)"]
  M --> SM{"Safe Mode ON?"}
  SM -- Yes --> SR{"Red Word?"}
  SR -- Yes --> RED["RED: Fraud & Security + Protection Clock"]
  SR -- No --> HUM["HUMAN: Specialist Review"]
  SM -- No --> RW{"Red Word (EN/Hinglish)?"}
  RW -- Yes --> RED
  RW -- No --> LG{"Hinglish / Hindi / >60% Unknown?"}
  LG -- Yes --> BQ["QUESTION: 5 Bilingual Topic Buttons"]
  LG -- No --> ML["DistilBERT + T=1.0003 + Conformal Shortlist"]
  ML --> L{"4-Lane Rules"}
  L --> RED
  L --> Q["QUESTION: 2 Options"]
  L --> AUTO["AUTO: Right Desk"]
  L --> HUM
```

---

## Core & Safety Features

### 1. Right-Desk Routing & Caring Reply
- **Problem & who it helps:** Customers like **Priya** (delayed transfer) need the right team and calm words without false refund promises.
- **What the user sees:** `AUTO ROUTED`, assigned desk (`Transfers`), and a calm reply.
- **How it works:** `backend/app.py` (`_route_message_core`) → `IntentPredictor.predict_probs` → `choose_lane` → `RepliesStore.get_reply`.
- **Files & functions:** `backend/predictor.py` (`predict_probs`), `backend/routing.py` (`choose_lane`, `get_desk`), `backend/replies_loader.py` (`get_reply`).
- **Demo:** Input: `"I sent money to my sister two hours ago and it still has not arrived."` → Output: `lane="auto"`, `desk="Transfers"`, `intent="transfer_not_received_by_recipient"`.
- **Limits:** Single-label classifier; two unrelated problems in one message pick one primary desk.
- **Judge Q&A:** *Why not ChatGPT?* Local CPU runs in `12.5 ms`, works offline, and keeps bank messages private. *Why macro-F1?* Training classes range from 32 to 168 rows.
- **Owner:** Dhruvesh (model) & Dipak (backend).

### 2. One Question (Conformal Shortlist)
- **Problem & who it helps:** Short, ambiguous queries like **Ramesh**'s `"card not working at shop please check pin 4412"` shouldn't be guessed blindly.
- **What the user sees:** `ONE QUESTION` card with 2 clickable buttons; clicking routes immediately.
- **How it works:** Conformal threshold `1 - qhat` (`qhat=0.869`) builds a shortlist; size 2–3 triggers `question`. Clicking calls `POST /answer`.
- **Files & functions:** `backend/routing.py` (`build_shortlist`), `backend/app.py` (`post_answer`), `frontend/src/components/CustomerChatView.jsx` (`handleOptionSelect`).
- **Demo:** Input: `"card not working at shop please check pin 4412"` → Output: `lane="question"`, buttons `"Get physical card"` & `"My PIN is blocked and I need to unblock it"`.
- **Limits:** Only asks when shortlist size is 2 or 3.
- **Judge Q&A:** *How is `qhat` chosen?* Calibrated on validation (`95.28%` coverage). *Does clicking re-run the model?* No, `/answer` routes directly to the chosen intent's desk.
- **Owner:** Dhruvesh & Jay.

### 3. Red Alert & Protection Clock
- **Problem & who it helps:** Theft victims like **Arjun** need urgent human review and clear RBI reporting deadlines.
- **What the user sees:** `RED ALERT · HUMAN FIRST`, pinned at the top of Agent Console, plus the **Protection Clock** asking transaction & alert dates, showing deadline, steps (freeze card, tell bank, call `1930` / `cybercrime.gov.in`, keep screenshots), and `"Estimate only..."` disclaimer.
- **How it works:** Triggered when `fraud_prob >= 0.20` or an English/Hinglish red phrase matches (with negation guard for `"no fraud"`). `compute_protection` applies RBI pre-31 Dec 2026 (3 working days) or >= 1 Jan 2027 (5 calendar days) rules from `protection_config.json`.
- **Files & functions:** `backend/routing.py`, `backend/protection.py` (`compute_protection`), `backend/protection_config.json`, `frontend/src/components/ProtectionClockCard.jsx`.
- **Demo:** Input: `"Someone stole my phone and used my card"` → Output: `lane="red"`, `desk="Fraud and security"`, `protection.headline="Report now"`.
- **Limits:** Holiday list only includes `2026-12-25` (editable in JSON).
- **Judge Q&A:** *Do you promise a refund?* Never — we always show `"Estimate only. Conditions apply..."`. *What if `"no fraud"` is typed?* Negation guard prevents false `red`.
- **Owner:** Dipak & Jay.

### 4. Secret Hider & Helper Card
- **Problem & who it helps:** Support agents (**Neha**) need context without exposing raw card numbers, PINs, or OTPs.
- **What the user sees:** `****` in place of card numbers/PINs/OTPs, plus Top-3 probabilities, confidence, shortlist size, urgency, and reason.
- **How it works:** Masked on both frontend (`maskSecrets.js`) and backend (`mask_secrets`) before prediction or saving to `corrections.csv`.
- **Files & functions:** `frontend/src/utils/maskSecrets.js`, `backend/security.py` (`mask_secrets`), `frontend/src/components/AgentDeskView.jsx`.
- **Demo:** Input: `"My card 4532 8810 2291 0044 was declined"` → Output: `helper_card.message="My card **** was declined"`, `desk="Card payments and refunds"`.
- **Limits:** Regex-based masking; prototype only, not PCI-certified.
- **Judge Q&A:** *Are raw digits ever saved?* No, `save_masked_feedback` masks before writing `corrections.csv`. *Are normal amounts masked?* No, `$45.50` and `Rs 12000` stay intact.
- **Owner:** Dipak & Jay.

### 5. Safe Mode & Offline Protection
- **Problem & who it helps:** If the AI model fails, times out (`> 2s`), or is broken in a demo, customers must never receive fake mock answers.
- **What the user sees:** Yellow banner `"Safe Mode: AI is off. A person will check your message."`, `"Break the AI"` toggle in Control Room, and an honest `"Message was NOT sent"` error if the server is unreachable.
- **How it works:** `INTENTFIT_MOCK=1` is required for mock mode. Missing/slow (`> 2s`) models set `safe_mode=True`; red words still go `red`, everything else goes `human`, `/why` & `/flip` return `503`.
- **Files & functions:** `backend/predictor.py` (`predict_probs`, `set_safe_mode`), `backend/app.py` (`post_safemode`, `_build_safe_mode_response`), `frontend/src/services/triageApi.js`.
- **Demo:** In Safe Mode, `"I sent money..."` → `lane="human"`, `intent="unknown"`, `safe_mode=True`; `"Someone stole my phone..."` → `lane="red"`.
- **Limits:** Manual toggle resets on server restart.
- **Judge Q&A:** *Does `/answer` still work in Safe Mode?* Yes. *What if the backend crashes?* `triageApi.js` refuses to invent a route and tells the user to call `1930` for fraud.
- **Owner:** Dipak & Jay.

### 6. Hinglish & Hindi Guard
- **Problem & who it helps:** Customers typing Hindi or Hinglish shouldn't be silently misclassified by an English-only model.
- **What the user sees:** `ONE QUESTION` with 5 bilingual topic buttons (`Paise bheje...`, `Top-up problem`, `ATM / cash problem`, `Card ya phone kho gaya...`, `Kuch aur`).
- **How it works:** `build_known_words.py` builds `known_words.json` (`2,232` words from `train_split.csv`). After checking Hinglish red words, `check_language_guard` flags Devanagari, `>= 2` Roman Hindi words, or `> 60%` unknown words (`0/995` false positives on `val_split.csv`).
- **Files & functions:** `model_training/build_known_words.py`, `backend/language_guard.py` (`check_language_guard`), `backend/app.py` (`post_answer` `desk:*`).
- **Demo:** Input: `"मेरा पैसा कट गया"` → Output: `lane="question"`, `not_understood=True`, `5` bilingual buttons.
- **Limits:** Does not translate Hindi; escalates to the chosen desk's human queue.
- **Judge Q&A:** *How many English messages are falsely flagged?* `0/995` on validation and `0/8` on typo rows. *What if someone says `"mera phone kho gaya"`?* Red-word check runs first → `red`.
- **Owner:** Dhruvesh & Dipak.

### 7. Control Room: Rush Hour, Mistake Price Slider, Ramesh Test & RBI FREE-AI
- **Problem & who it helps:** Judges and operators need to see volume impact, threshold sensitivity, broken-English safety, and governance.
- **What the user sees:**
  - **Rush Hour:** `3,080` test messages comparing baseline (`0.3925` Harm/msg) vs. live lanes (`0.0823` Harm/msg).
  - **Mistake Price Slider:** Adjusts `auto_threshold` (`0.65`–`0.98`, default `0.85` from `router.json`).
  - **Ramesh Test (`GET /rameshtest`):** Runs `testing/ramesh_test.json` live, separating `understood` from `sent_to_human`.
  - **RBI FREE-AI (`GET /rbichecklist`):** 10-item self-check (`Done` / `Partial` / `Not done`) with the 13 Aug 2025 non-binding disclaimer.
- **Files & functions:** `backend/harm_score.py`, `backend/ramesh.py` (`run_ramesh_suite`), `frontend/src/components/ControlRoomView.jsx`, `frontend/src/components/GovernancePanels.jsx`.
- **Demo:** `GET /rameshtest` on 3 examples → `3/3 safe`, `1/3 understood`, `2/3 sent_to_human`.
- **Limits:** RBI item 8 (random-sample human audit of `auto` routes) is honestly marked `Not done`.
- **Judge Q&A:** *Is RBI FREE-AI a compliance certificate?* No, it is a prototype self-check against the 13 Aug 2025 committee recommendations. *Why separate understood vs human?* Escalating safely is not the same as understanding.
- **Owner:** Jay & Aditya.

### 8. Fool My Bot, Why & Flip It
- **Problem & who it helps:** **Neha** can correct wrong predictions and inspect which words drove a decision.
- **What the user sees:** `"Wrong answer?"` dropdown saving masked corrections (`POST /feedback`), plus `"WHY & FLIP IT"` word-removal buttons (`POST /why`, `POST /flip`).
- **Files & functions:** `backend/storage.py` (`save_masked_feedback`), `backend/explain.py` (`explain_why`, `flip_it`), `frontend/src/components/AgentDeskView.jsx`.
- **Demo:** `POST /flip` (`"My top up is pending"` → `"My top up failed"`) → `pending_top_up` → `top_up_failed` (`intent_changed=True`).
- **Limits:** `corrections.csv` is logged for offline review, not live online retraining.
- **Owner:** Dipak & Jay.

### 9. Intent Collision Resolver
- **Problem & who it helps:** When two BANKING77 intents look alike (such as `transfer_not_received_by_recipient` vs. `balance_not_updated_after_bank_transfer`), a generic prompt confuses **Priya** or **Ramesh**.
- **What the user sees:** One specific clarifying question from `testing/collisions.json` (built from validation mistakes only), up to 3 shortlist buttons, and a **"None of these"** button.
- **How it works:** When `lane == "question"`, `resolve_question` picks the collision pair in `shortlist` with the highest combined probability. Clicking `"None of these"` calls `/answer` and routes straight to `human` (never asking a second question). Agent Console displays `Confused`, `Asked`, and `Customer picked`.
- **Files & functions:** `testing/collisions.json`, `backend/collisions.py` (`resolve_question`), `backend/pipeline.py`, `frontend/src/components/AgentDeskView.jsx`.
- **Demo:** Shortlist of `transfer_not_received_by_recipient` (`0.45`) + `balance_not_updated_after_bank_transfer` (`0.40`) → asks `"Is your transfer missing on the receiver's side, or is your own balance not updated?"` + 3 intent buttons + `"None of these"`.
- **Limits:** Only covers pairs observed on validation; unmatched shortlists fall back to a general question.
- **Judge Q&A:** *Did you use test mistakes to write questions?* No — only `val_predictions.csv` (`995` rows). *Can it loop into a second question?* Never — `/answer` always routes to `auto`, `red`, or `human`.
- **Owner:** Dhruvesh & Jay.

### 10. Repeat-Contact Intelligence
- **Problem & who it helps:** If **Priya** writes 3 times about an unresolved transfer, normal auto-routing keeps looping her. **Neha** needs to see the repeat history and escalate.
- **What the user sees:** Demo customer dropdown (`Anonymous`, `Priya`, `Arjun`, `Ramesh`) in Customer Chat; repeat badge, message history, `"Resolved"`, and `"Not the same issue"` buttons in Agent Console (escalated cases sorted right after `red`).
- **How it works:** `CaseStore` (`backend/cases.py`) groups open `/route` contacts by `(customer_id, desk)` within 7 days (customer-only in Safe Mode), ignoring 60s duplicates. Contact 2 marks `"Repeat contact"`; contact 3+ escalates to `human` (`red` stays `red`) with `urgency="high"`. `/answer` moves the message to the newly selected desk's case.
- **Files & functions:** `backend/cases.py` (`CaseStore`), `backend/app.py` (`GET /cases`, `POST /case/resolve`, `POST /case/split`, `POST /case/reset`), `frontend/src/components/CustomerChatView.jsx`, `frontend/src/components/AgentDeskView.jsx`.
- **Demo:** 3 messages from `Priya` on `Transfers` → contact 3 escalates (`lane="human"`, `urgency="high"`, reason `"Repeated unresolved issue: 3 contacts about Transfers. Priority escalation recommended."`).
- **Limits:** The `customer_id` selector is a demo dropdown, not a real login; cases are stored in memory and lost on server restart; matching by desk can join two different problems on the same desk or miss a related problem routed to another desk.
- **Judge Q&A:** *What if a customer sends a theft message on contact 3?* `red` always stays `red`. *How do you prevent double-counting on refresh or `/why`?* `/why`, `/flip`, `/answer`, and identical messages within 60 seconds are not counted as new contacts.
- **Owner:** Dipak & Jay.
