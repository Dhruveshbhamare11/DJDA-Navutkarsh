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

    // Mask 9 to 19 digit card, account, or 12-digit Aadhaar numbers (with optional spaces or hyphens)
    sanitized = sanitized.replace(/\b(?:\d[ -]*?){9,19}\b/g, "****");

    // Mask explicit PIN, OTP, CVV, or passcode values
    sanitized = sanitized.replace(
      /\b(pin|otp|passcode|cvv|security\s*code|verification\s*code)((?:\s+(?:is|was|no|number))?[\s:=-]*)\d{3,8}\b/gi,
      (_, label, sep) => `${label}${sep}****`
    );

    // Mask prefix phrasing like "4321 is my otp" or "998811 was my pin"
    sanitized = sanitized.replace(
      /\b\d{3,8}(\s+(?:is|was)\s+(?:my\s+)?(?:pin|otp|passcode|cvv|security\s*code|verification\s*code))\b/gi,
      (_, suffix) => `****${suffix}`
    );

    // Mask "my password is <secret>" or "password: <secret>"
    sanitized = sanitized.replace(
      /\b(password)((?:\s+(?:is|was))?[\s:=-]*)\S+/gi,
      (_, label, sep) => `${label}${sep}****`
    );

    return sanitized;
  } catch (err) {
    console.error("Failed to mask sensitive tokens:", err);
    return "[message redacted]";
  }
}
