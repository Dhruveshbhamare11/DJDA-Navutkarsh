"""Secret Hider and message sanitization utilities (Step 4)."""

import re

# Hard cap required by PROJECT.md so long inputs cannot slow CPU inference.
MAX_MESSAGE_LENGTH = 500

# Matches 13-19 digit card numbers with optional spaces or hyphens.
_CARD_PATTERN = re.compile(r"\b(?:\d[ -]*?){13,19}\b")

# Matches explicit PIN, OTP, CVV, or passcode values while preserving the label.
_PIN_OTP_PATTERN = re.compile(
    r"\b(pin|otp|passcode|cvv|security\s*code|verification\s*code)\b"
    r"((?:\s+(?:is|was|no|number))?[\s:=-]*)\d{3,8}\b",
    re.IGNORECASE,
)


def mask_secrets(text: str) -> str:
    """Mask card numbers, PINs, OTPs, and CVVs with **** and cap length at 500 chars."""
    try:
        # Trim whitespace and cap length before running regexes.
        capped = text.strip()[:MAX_MESSAGE_LENGTH]
        masked = _CARD_PATTERN.sub("****", capped)
        masked = _PIN_OTP_PATTERN.sub(r"\1\2****", masked)
        return masked
    except Exception:
        # Fail closed so raw text is never returned if regex evaluation fails.
        return "****"

