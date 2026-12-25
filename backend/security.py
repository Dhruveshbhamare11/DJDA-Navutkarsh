"""Secret Hider and message sanitization utilities (Step 4)."""

import re

MAX_MESSAGE_LENGTH = 500

# Matches 13-19 digit card numbers with optional spaces or hyphens.
_CARD_PATTERN = re.compile(r"\b(?:\d[ -]*?){13,19}\b")

# Matches explicit PIN, OTP, CVV, or passcode values (3-8 digits) while keeping the label.
_PIN_OTP_PATTERN = re.compile(
    r"\b(pin|otp|passcode|cvv|security\s*code|verification\s*code)\b"
    r"((?:\s+(?:is|was|no|number))?[\s:=-]*)\d{3,8}\b",
    re.IGNORECASE,
)


def mask_secrets(text: str) -> str:
    """Mask card numbers, PINs, OTPs, and CVVs with **** and cap length at 500 chars."""
    try:
        capped = text.strip()[:MAX_MESSAGE_LENGTH]
        masked = _CARD_PATTERN.sub("****", capped)
        masked = _PIN_OTP_PATTERN.sub(r"\1\2****", masked)
        return masked
    except Exception:
        return "****"

