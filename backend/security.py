"""Secret Hider and message sanitization utilities (Step 4)."""

import re

# Hard cap required by PROJECT.md so long inputs cannot slow CPU inference.
MAX_MESSAGE_LENGTH = 500

# Matches 9-19 digit card, account, or 12-digit Aadhaar numbers with optional spaces/hyphens.
_CARD_ACCOUNT_PATTERN = re.compile(r"\b(?:\d[ -]*?){9,19}\b")

# Matches explicit PIN, OTP, CVV, or passcode values while preserving the label.
_PIN_OTP_PATTERN = re.compile(
    r"\b(pin|otp|passcode|cvv|security\s*code|verification\s*code)\b"
    r"((?:\s+(?:is|was|no|number))?[\s:=-]*)\d{3,8}\b",
    re.IGNORECASE,
)

# Matches prefix phrasing like "4321 is my otp" or "998811 was my pin".
_PREFIX_PIN_OTP_PATTERN = re.compile(
    r"\b\d{3,8}(\s+(?:is|was)\s+(?:my\s+)?(?:pin|otp|passcode|cvv|security\s*code|verification\s*code))\b",
    re.IGNORECASE,
)

# Matches "my password is <secret>" or "password: <secret>".
_PASSWORD_PATTERN = re.compile(
    r"\b(password)\b((?:\s+(?:is|was))?[\s:=-]*)\S+",
    re.IGNORECASE,
)


def mask_secrets(text: str) -> str:
    """Mask card/account/Aadhaar numbers, PINs, OTPs, CVVs, and passwords with ****."""
    try:
        # Trim whitespace and cap length before running regexes.
        capped = text.strip()[:MAX_MESSAGE_LENGTH]
        masked = _CARD_ACCOUNT_PATTERN.sub("****", capped)
        masked = _PIN_OTP_PATTERN.sub(r"\1\2****", masked)
        masked = _PREFIX_PIN_OTP_PATTERN.sub(r"****\1", masked)
        masked = _PASSWORD_PATTERN.sub(r"\1\2****", masked)
        return masked
    except Exception:
        # Fail closed so raw text is never returned if regex evaluation fails.
        return "****"

