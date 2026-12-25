/**
 * Masks sensitive banking details (card numbers, PINs, OTPs, CVVs)
 * before displaying or persisting customer messages.
 *
 * @param {string} rawText - Unmasked customer message text
 * @returns {string} Masked message safe for UI and storage
 */
export function maskSensitiveTokens(rawText) {
  try {
    if (typeof rawText !== "string") {
      return "";
    }

    let sanitized = rawText.slice(0, 500);

    // Mask 12 to 19 digit card/account sequences (with optional spaces or hyphens)
    sanitized = sanitized.replace(/\b(?:\d[ -]*?){12,19}\b/g, "****");

    // Mask explicit PIN, OTP, CVV, or passcode values
    sanitized = sanitized.replace(
      /\b(pin|otp|cvv|passcode|code)\s*[:=#-]?\s*\d{3,8}\b/gi,
      (_, label) => `${label} ****`
    );

    // Mask standalone 4-to-6 digit verification codes preceded by "is" or "was"
    sanitized = sanitized.replace(
      /\b(is|was)\s+\d{4,6}\b/gi,
      (_, verb) => `${verb} ****`
    );

    return sanitized;
  } catch (err) {
    console.error("Failed to mask sensitive tokens:", err);
    return "[message redacted]";
  }
}
