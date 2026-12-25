import { maskSensitiveTokens } from "../utils/maskSecrets.js";
import { SAMPLE_INTENT_CATALOG, SAMPLE_RUSH_HOUR_ROWS } from "../data/sampleData.js";

const REQUEST_TIMEOUT_MS = 3500;

/**
 * Helper to perform JSON fetch with a strict timeout.
 *
 * @param {string} url - Endpoint path
 * @param {RequestInit} options - Fetch options
 * @returns {Promise<any>} Parsed JSON payload
 */
async function fetchWithTimeout(url, options = {}) {
  const controller = new AbortController();
  const timerId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const response = await fetch(url, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {})
      },
      signal: controller.signal
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status} from ${url}`);
    }
    return await response.json();
  } finally {
    clearTimeout(timerId);
  }
}

/**
 * Local deterministic SAMPLE router used only when the FastAPI backend is offline.
 * Mirrors the lane rules from PROJECT.md so all 4 lanes can be demonstrated cleanly.
 */
function buildSampleRoute(maskedMessage, autoThreshold = 0.9) {
  const lower = maskedMessage.toLowerCase();
  const redWords = ["stolen", "fraud", "hacked", "scam", "someone used", "didn't make", "unauthorised"];
  const hasRedWord = redWords.some((word) => lower.includes(word));

  if (hasRedWord) {
    return {
      lane: "red",
      intent: "compromised_card",
      desk: "Fraud and security",
      reply:
        "We have flagged this as urgent for our Fraud and Security specialists. A human team member is reviewing your message right away—please do not share any PIN or OTP.",
      options: [],
      helper_card: {
        message: maskedMessage,
        top3: [
          { intent: "compromised_card", prob: 0.78 },
          { intent: "lost_or_stolen_card", prob: 0.16 },
          { intent: "card_payment_not_recognised", prob: 0.04 }
        ],
        shortlist_size: 2,
        desk_confidence: 0.98,
        urgency: "high",
        reason: "Fraud keyword or high fraud-desk probability detected"
      }
    };
  }

  if (lower.includes("not working") || lower.includes("check") || maskedMessage.split(/\s+/).length <= 7) {
    return {
      lane: "question",
      intent: "declined_card_payment",
      desk: "Card payments and refunds",
      reply: "To connect you with the right team quickly, which of these best matches what happened?",
      options: [
        { intent: "declined_card_payment", label: "My card payment was declined at checkout" },
        { intent: "pin_blocked", label: "My PIN is blocked or needs resetting" }
      ],
      helper_card: {
        message: maskedMessage,
        top3: [
          { intent: "declined_card_payment", prob: 0.44 },
          { intent: "pin_blocked", prob: 0.39 },
          { intent: "card_not_working", prob: 0.11 }
        ],
        shortlist_size: 2,
        desk_confidence: 0.55,
        urgency: "normal",
        reason: "Shortlist size 2 — asking one clarifying question"
      }
    };
  }

  if (lower.includes("transfer") || lower.includes("sent") || lower.includes("arrived")) {
    const confidence = 0.92;
    const isAuto = confidence >= autoThreshold;
    return {
      lane: isAuto ? "auto" : "human",
      intent: "transfer_not_received_by_recipient",
      desk: "Transfers",
      reply:
        "I have routed your message to our Transfers team so they can check the status of your payment and update you calmly.",
      options: [],
      helper_card: {
        message: maskedMessage,
        top3: [
          { intent: "transfer_not_received_by_recipient", prob: 0.87 },
          { intent: "pending_transfer", prob: 0.08 },
          { intent: "failed_transfer", prob: 0.03 }
        ],
        shortlist_size: 1,
        desk_confidence: confidence,
        urgency: "normal",
        reason: isAuto
          ? "High desk confidence and shortlist <= 1"
          : "Below raised Mistake Price threshold — escalated to human"
      }
    };
  }

  return {
    lane: "human",
    intent: "verify_my_identity",
    desk: "Account and identity",
    reply:
      "I have sent your request to a support specialist so they can review the details carefully and assist you.",
    options: [],
    helper_card: {
      message: maskedMessage,
      top3: [
        { intent: "verify_my_identity", prob: 0.28 },
        { intent: "card_arrival", prob: 0.24 },
        { intent: "refund_not_showing_up", prob: 0.19 }
      ],
      shortlist_size: 6,
      desk_confidence: 0.42,
      urgency: "normal",
      reason: "Top intent probability under 0.30 — routed to human review"
    }
  };
}

export async function checkBackendHealth() {
  try {
    const data = await fetchWithTimeout("/health", { method: "GET" });
    return { online: true, mode: data.mode || "model" };
  } catch {
    return { online: false, mode: "sample" };
  }
}

export async function routeCustomerMessage(rawMessage, autoThreshold = 0.9) {
  const masked = maskSensitiveTokens(rawMessage);
  try {
    const data = await fetchWithTimeout("/route", {
      method: "POST",
      body: JSON.stringify({ message: masked, auto_threshold: autoThreshold })
    });
    return { ...data, isSample: false };
  } catch {
    return { ...buildSampleRoute(masked, autoThreshold), isSample: true };
  }
}

export async function submitClarifyingAnswer(rawMessage, chosenIntent) {
  const masked = maskSensitiveTokens(rawMessage);
  try {
    const data = await fetchWithTimeout("/answer", {
      method: "POST",
      body: JSON.stringify({ message: masked, intent: chosenIntent })
    });
    return { ...data, isSample: false };
  } catch {
    const match = SAMPLE_INTENT_CATALOG.find((item) => item.intent === chosenIntent);
    const desk = match ? match.desk : "Cards";
    return {
      lane: "auto",
      intent: chosenIntent,
      desk,
      reply: `Thank you for confirming. Your request is now with our ${desk} team.`,
      options: [],
      helper_card: {
        message: masked,
        top3: [{ intent: chosenIntent, prob: 0.99 }],
        shortlist_size: 1,
        desk_confidence: 0.99,
        urgency: "normal",
        reason: "Customer confirmed intent via one-question button"
      },
      isSample: true
    };
  }
}

export async function submitWrongAnswerFeedback(rawMessage, correctIntent) {
  const masked = maskSensitiveTokens(rawMessage);
  try {
    return await fetchWithTimeout("/feedback", {
      method: "POST",
      body: JSON.stringify({ message: masked, correct_intent: correctIntent })
    });
  } catch {
    return { saved: true, isSample: true };
  }
}

export async function loadIntentCatalog() {
  try {
    return await fetchWithTimeout("/intents", { method: "GET" });
  } catch {
    return SAMPLE_INTENT_CATALOG;
  }
}

export async function loadRushHourReplay() {
  try {
    const rows = await fetchWithTimeout("/rushhour", { method: "GET" });
    return { rows, isSample: false };
  } catch {
    return { rows: SAMPLE_RUSH_HOUR_ROWS, isSample: true };
  }
}
