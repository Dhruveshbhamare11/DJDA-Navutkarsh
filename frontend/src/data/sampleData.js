/**
 * SAMPLE dataset matching the IntentFit API contract (PROJECT.md).
 * Clearly labeled SAMPLE in the UI whenever Person 2's backend is offline.
 */

export const HARM_WEIGHT_RULES = [
  { event: "True desk is Fraud & Security and missed (not RED)", points: 10 },
  { event: "Question asked and true intent is missing", points: 3.5 },
  { event: "Routed automatically to wrong desk", points: 3 },
  { event: "False red alert or escalated to human review", points: 1 },
  { event: "Question asked and true intent is in options", points: 0.5 },
  { event: "Correct automatic route or correct red alert", points: 0 }
];

export const SAMPLE_INTENT_CATALOG = [
  { intent: "compromised_card", desk: "Fraud and security" },
  { intent: "lost_or_stolen_card", desk: "Fraud and security" },
  { intent: "card_payment_not_recognised", desk: "Fraud and security" },
  { intent: "transfer_not_received_by_recipient", desk: "Transfers" },
  { intent: "pending_transfer", desk: "Transfers" },
  { intent: "failed_transfer", desk: "Transfers" },
  { intent: "declined_card_payment", desk: "Card payments and refunds" },
  { intent: "request_refund", desk: "Card payments and refunds" },
  { intent: "refund_not_showing_up", desk: "Card payments and refunds" },
  { intent: "topping_up_by_card", desk: "Top-ups" },
  { intent: "top_up_failed", desk: "Top-ups" },
  { intent: "atm_support", desk: "Cash and ATM" },
  { intent: "cash_withdrawal_not_recognised", desk: "Cash and ATM" },
  { intent: "exchange_rate", desk: "Currency exchange" },
  { intent: "verify_my_identity", desk: "Account and identity" },
  { intent: "pin_blocked", desk: "Account and identity" },
  { intent: "card_arrival", desk: "Cards" }
];

export const SAMPLE_PERSONA_PROMPTS = [
  {
    name: "Priya",
    tag: "Transfer delay • Calm help",
    message: "I sent Rs 12000 to my sister two hours ago and it still has not arrived in her account."
  },
  {
    name: "Arjun",
    tag: "Lost phone • Red alert",
    message: "My phone was stolen on the train and someone used my card 4532 8810 2291 0044 with OTP 849201."
  },
  {
    name: "Ramesh",
    tag: "Short message • One question",
    message: "card not working at shop please check pin 4412"
  }
];

export const SAMPLE_RUSH_HOUR_ROWS = [
  {
    message: "Someone used my card **** at an ATM in Pune and I never made this withdrawal",
    true_desk: "Fraud and security",
    baseline: { desk: "Cash and ATM", points: 10 },
    ours: { lane: "red", desk: "Fraud and security", points: 0 }
  },
  {
    message: "My transfer of 4500 has been pending since morning",
    true_desk: "Transfers",
    baseline: { desk: "Transfers", points: 0 },
    ours: { lane: "auto", desk: "Transfers", points: 0 }
  },
  {
    message: "Shop payment failed twice even though balance is fine",
    true_desk: "Card payments and refunds",
    baseline: { desk: "Top-ups", points: 3 },
    ours: { lane: "question", desk: "Card payments and refunds", points: 0.5 }
  },
  {
    message: "My phone is lost and I think my account is hacked",
    true_desk: "Fraud and security",
    baseline: { desk: "Account and identity", points: 10 },
    ours: { lane: "red", desk: "Fraud and security", points: 0 }
  },
  {
    message: "Why was I charged extra on my EUR card conversion?",
    true_desk: "Currency exchange",
    baseline: { desk: "Card payments and refunds", points: 3 },
    ours: { lane: "human", desk: "Currency exchange", points: 1 }
  },
  {
    message: "Refund from merchant still not credited after 5 days",
    true_desk: "Card payments and refunds",
    baseline: { desk: "Card payments and refunds", points: 0 },
    ours: { lane: "auto", desk: "Card payments and refunds", points: 0 }
  }
];

export const SAMPLE_MODEL_REPORT = {
  baselineAccuracyPct: 80.4,
  fineTunedMacroF1Pct: 92.7,
  baselineHarmTotal: 0.39,
  oursHarmTotal: 0.08,
  cpuSingleLatencyMs: 9.3,
  cpuBatch32LatencyMs: 398,
  stressTests: [
    { label: "Easy & Fraud queries (50-msg audit)", baseline: "—", ours: "100%" },
    { label: "Typos & informal spelling (50-msg audit)", baseline: "—", ours: "63% desk" },
    { label: "Name & amount invariance", baseline: "—", ours: "100%" }
  ]
};
