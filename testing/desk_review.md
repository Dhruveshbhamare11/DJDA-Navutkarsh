# Person 4 — Desk Mapping Review (All 77 Intents)

Checked all 77 intents in `backend/model/router.json` against the 8-desk keyword rules in `PROJECT.md` Section 5.

## Desk Counts
- **Cards:** 18
- **Transfers:** 11
- **Account and identity:** 11
- **Top-ups:** 10
- **Card payments and refunds:** 8
- **Fraud and security:** 7
- **Cash and ATM:** 7
- **Currency exchange:** 5

## Potential Mappings to Flag to the Team
1. **`wrong_exchange_rate_for_cash_withdrawal` → currently `Cash and ATM`**  
   *Why:* Rule 4 (`cash`) runs before Rule 5 (`exchange`). If the team prefers exchange-rate disputes to go to **Currency exchange**, swap or refine the rule; otherwise **Cash and ATM** is fine because it involves an ATM withdrawal.
2. **`card_swallowed` → currently `Fraud and security`**  
   *Why:* Rule 1 (`swallowed`) routes swallowed cards to **Fraud and security** as a safety precaution, though some banks handle ATM-retained cards in **Cash and ATM**. Keeping it in **Fraud and security** is safer for a lost/retained card.
3. **`balance_not_updated_after_cheque_or_cash_deposit` → currently `Cash and ATM`**  
   *Why:* Rule 4 (`cash`) matches before any top-up keyword; reasonable, though cheque deposits could also belong to **Top-ups**.
4. **`apple_pay_or_google_pay` → currently `Cards`**  
   *Why:* Falls through to default `Cards` desk (reasonable, since it is card-linking to a wallet).

All other 73 intents map cleanly to their expected desks.
