# Step 9 Learning Notes: Why & Flip It (Explainability)

This note explains **how Step 9 works** in simple language—how **Why** finds which words matter most, and how **Flip It** shows what happens when a user edits a message.

---

## 1. How "Why" Works (`POST /why`)

Suppose a customer writes: `"My card was stolen yesterday"`.
How do we know *which word* made the AI pick `lost_or_stolen_card`?

```mermaid
flowchart TD
    Base["Original: 'My card was stolen yesterday'\nTop intent: lost_or_stolen_card (0.72)"] --> W1["Remove 'My' -> 'card was stolen yesterday'\nProb stays 0.72 (drop = 0.00)"]
    Base --> W2["Remove 'stolen' -> 'My card was yesterday'\nProb drops to 0.00 (drop = +0.72!)"]
    W2 --> Top["'stolen' has the biggest drop -> Most important word!"]
```

### Step-by-Step
1. Mask any card numbers, PINs, or OTPs first (`mask_secrets`).
2. Get the AI's **base probability** for the top intent (e.g. `0.72`).
3. Remove **one word at a time** and re-run the model.
4. Calculate `drop = base_prob - new_prob`.
5. Sort words from **highest drop** to lowest—those top words are *why* the model made its decision.

---

## 2. How "Flip It" Works (`POST /flip`)

**Flip It** lets a judge or user edit a few words and see the routing decision change live:
1. Run `mask_secrets` + `predict_probs` + `choose_lane` on `original_message`.
2. Run the exact same pipeline on `edited_message`.
3. Return both summaries plus `intent_changed`, `lane_changed`, and `desk_changed` booleans.

---

## 3. Core Terms Explained Simply

| Term | Simple Meaning |
|---|---|
| **Leave-One-Out Perturbation** | Removing one word at a time from a sentence and re-testing the AI to measure how important that word was. |
| **Confidence Drop (`drop`)** | `base_prob - new_prob`. A large positive drop means removing that word made the AI much less sure of its original answer. |
| **Counterfactual ("Flip It")** | Testing a small edit to an input (like changing *"transfer delayed"* to *"card stolen"*) to see if it flips the AI's prediction or safety lane. |

