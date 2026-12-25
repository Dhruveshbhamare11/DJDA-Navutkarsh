# Person 4 — Pitch, Demo Script & Judge Q&A

## 2-Minute Pitch Script
1. **The Problem (20s):** Fintech support teams get thousands of messages a day. Standard classifiers either guess blindly—routing a stolen-card alert to the wrong team—or force humans to read everything.
2. **Our Solution (30s):** **IntentFit** pairs a fine-tuned DistilBERT model (`77` banking intents) with **4-lane harm-aware routing**:
   - **Red Alert:** Catches theft/fraud immediately for a human specialist.
   - **Auto:** High-confidence, single-shortlist queries go straight to the right desk.
   - **One Question:** When 2–3 intents are plausible, we ask one simple tap question.
   - **Human:** Low-confidence or off-topic queries escalate safely.
3. **Live Demo (45s):**
   - Show **Customer Chat** (Arjun's stolen phone → `RED ALERT` + `****` secret masking; Ramesh's short query → `ONE QUESTION` tap buttons).
   - Show **Agent Console** (Red Alert pinned first, Helper Card, Why & Flip It, Fool My Bot).
   - Show **Control Room** (Rush Hour replay: Harm Score drops **78.7%**, from `0.3925` on baseline to `0.0836` per message).
4. **Close (25s):** `92.76%` test accuracy (`0.9273` macro-F1), `12–14 ms` CPU latency, offline-ready, and zero unmasked secrets saved.

---

## Judge Q&A (Task 6)

1. **Why not ChatGPT?**  
   Customer banking messages contain card numbers, PINs, and OTPs. IntentFit runs **100% locally and offline** (`12–14 ms` CPU latency, zero API cost, secrets masked as `****` before storage), whereas sending raw customer messages to an external LLM adds latency, cost, and privacy risk.
2. **What changed from the baseline?**  
   - **Model:** Frozen DistilBERT (`E0`: `80.42%` acc, `0.8030` macro-F1) → Full fine-tune with R-Drop `0.7` (`E6_s44`: **`92.76%` acc, `0.9273` macro-F1**).
   - **Safety:** Baseline auto-routes everything (`0.3925` Harm Score/msg). Adding calibrated temperature scaling (`T=1.0003`), conformal shortlists (`qhat=0.869`), and 4 lanes cuts Harm Score to **`0.0836`** (**-78.7%**).
3. **Where does it still fail?**  
   Near-duplicate intent pairs (`why_verify_identity` vs `verify_my_identity`, `card_delivery_estimate` vs `card_arrival`, `top_up_reverted` vs `top_up_failed`), heavy typos (`62.5%` desk acc on our 8 typo cases), and messages with two unrelated problems (`33.3%`).
4. **Who decided the desks?**  
   The 8-desk keyword table was defined in `PROJECT.md` Section 5 as our initial grouping, and Person 4 reviewed all 77 intents in `testing/desk_review.md` (flagging edge cases like `wrong_exchange_rate_for_cash_withdrawal`).
5. **What happens at higher volume?**  
   A single CPU worker handles **`~78 req/s`** (`12.5 ms` median latency). Because ~`88%` of clear queries auto-route with **`98.2%` desk accuracy**, human agents only review the ~`10%` of messages that are actually risky or ambiguous.

---

## Demo Video & Practice Checklist (Task 7)
- [ ] Practice pitch twice with a 2-minute timer.
- [ ] Record screen walkthrough (Overview → Customer Chat → Agent Console → Control Room) with Wi-Fi off to prove offline readiness.
