"""Rule-based small-talk and basic-question matcher using testing/basic_replies.json."""

from difflib import SequenceMatcher
import json
from pathlib import Path
import re
from typing import Optional

_DEFAULT_BASIC_REPLIES_PATH = Path(__file__).resolve().parent.parent / "testing" / "basic_replies.json"
_ALIAS_TO_TYPE = {
    "helo sir": "greeting",
    "hi there": "greeting",
    "hey there": "greeting",
    "what is your work": "capability",
    "whats your work": "capability",
    "what is ur work": "capability",
    "what do you help with": "capability",
    "how do you work": "capability",
    "tel me about yourself": "identity",
    "who made you": "identity",
    "asdfgh": "unclear",
    "qwerty": "unclear",
    "zxcv": "unclear",
    "zxcvbn": "unclear",
}


def _normalize_text(text: str) -> str:
    """Lowercase, strip punctuation/emoji, and collapse whitespace."""
    # Keep Unicode word characters and spaces so English/Hinglish/Hindi tokens survive.
    cleaned = re.sub(r"[^\w\s]", " ", text.lower(), flags=re.UNICODE)
    return re.sub(r"\s+", " ", cleaned).strip()


def _squeeze_repeats(text: str) -> str:
    """Collapse repeated consecutive characters (e.g., 'hii' -> 'hi', 'hellooo' -> 'helo')."""
    return re.sub(r"(.)\1+", r"\1", text)


class SmallTalkMatcher:
    """Loads testing/basic_replies.json and matches whole-message small talk."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or _DEFAULT_BASIC_REPLIES_PATH
        self.entries: list[dict] = []
        self._exact_map: dict[str, dict] = {}
        self._long_phrases: list[tuple[str, dict]] = []
        self.reload()

    def reload(self) -> None:
        """Load basic_replies.json into fast exact and fuzzy lookup tables."""
        self.entries = []
        self._exact_map = {}
        self._long_phrases = []
        if not self.path.is_file():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                return
            for item in raw:
                if not isinstance(item, dict):
                    continue
                entry = {
                    "type": str(item.get("type", "unclear")),
                    "reply": str(item.get("reply", "")),
                    "show_topics": bool(item.get("show_topics", False)),
                }
                self.entries.append(entry)
                for ex in item.get("examples", []):
                    norm = _squeeze_repeats(_normalize_text(str(ex)))
                    if not norm:
                        continue
                    self._exact_map[norm] = entry
                    if len(norm) >= 8 and " " in norm:
                        self._long_phrases.append((norm, entry))
        except Exception:
            self.entries = []
            self._exact_map = {}
            self._long_phrases = []

    def match(self, message: str) -> Optional[dict]:
        """Return matching small-talk entry only when the WHOLE message is small talk."""
        norm = _normalize_text(message)
        if not norm:
            # Pure punctuation or emoji-only input (e.g., "???", "👋").
            return self._find_by_type("unclear")

        squeezed = _squeeze_repeats(norm)
        if squeezed in self._exact_map:
            return self._exact_map[squeezed]

        if squeezed in _ALIAS_TO_TYPE:
            return self._find_by_type(_ALIAS_TO_TYPE[squeezed])

        # Allow small typos only in longer multi-word phrases, never in short words like hi/no.
        if len(squeezed) >= 7 and " " in squeezed:
            best_entry = None
            best_ratio = 0.0
            for phrase, entry in self._long_phrases:
                ratio = SequenceMatcher(None, squeezed, phrase).ratio()
                if ratio >= 0.85 and ratio > best_ratio:
                    best_ratio = ratio
                    best_entry = entry
            if best_entry is not None:
                return best_entry
        return None

    def _find_by_type(self, entry_type: str) -> Optional[dict]:
        for entry in self.entries:
            if entry["type"] == entry_type:
                return entry
        return None


_DEFAULT_MATCHER = SmallTalkMatcher()


def match_smalltalk(message: str) -> Optional[dict]:
    """Match a customer message against testing/basic_replies.json."""
    return _DEFAULT_MATCHER.match(message)


DESK_GUIDANCE: dict[str, str] = {
    "Fraud and security": "What to do right now: freeze your card in the app if you can, change your passcode from a safe device, and never share your PIN, OTP, or CVV with anyone.",
    "Top-ups": "Quick check: verify your funding card limit and any 3DS approval prompt, and hold off on retrying if a top-up still shows pending.",
    "Transfers": "Quick check: look at your transfer status in the activity tab and double-check the recipient details before sending anything again.",
    "Cash and ATM": "Helpful tip: keep your ATM receipt or note the ATM location, time, and the exact amount requested vs. dispensed.",
    "Currency exchange": "Quick check: review the live conversion rate and any fee breakdown shown in your app before confirming.",
    "Card payments and refunds": "Quick check: make sure your card isn't frozen and online/international payments are enabled; if a charge is still pending, wait for settlement before retrying.",
    "Account and identity": "Helpful tip: use a clear, well-lit photo of your document and only upload IDs through the official verification screen.",
    "Cards": "Quick check: confirm your card status and delivery address in the app, and avoid typing your full card number or PIN here.",
}

DESK_MCQ_FOLLOWUPS: dict[str, tuple[str, list[dict[str, str]]]] = {
    "Transfers": (
        "Got it — which of these best matches your Transfers team issue? Pick one below so I can help right away. A team member will review it.",
        [
            {"intent": "transfer_not_received_by_recipient", "label": "Money sent, but receiver hasn't got it"},
            {"intent": "pending_transfer", "label": "Transfer is still showing as pending"},
            {"intent": "failed_transfer", "label": "My transfer failed or didn't go through"},
            {"intent": "none_of_these", "label": "None of these (connect to human)"},
        ],
    ),
    "Top-ups": (
        "Got it — which of these best matches your Top-ups team issue? Pick one below so I can help right away. A team member will review it.",
        [
            {"intent": "pending_top_up", "label": "My top-up is still pending"},
            {"intent": "top_up_failed", "label": "My top-up failed immediately"},
            {"intent": "top_up_reverted", "label": "Top-up went through then got reversed"},
            {"intent": "none_of_these", "label": "None of these (connect to human)"},
        ],
    ),
    "Cash and ATM": (
        "Got it — which of these best matches your Cash and ATM team issue? Pick one below so I can help right away. A team member will review it.",
        [
            {"intent": "wrong_amount_of_cash_received", "label": "ATM gave the wrong cash amount"},
            {"intent": "declined_cash_withdrawal", "label": "ATM declined my cash withdrawal"},
            {"intent": "pending_cash_withdrawal", "label": "Cash didn't come out, amount is pending"},
            {"intent": "none_of_these", "label": "None of these (connect to human)"},
        ],
    ),
}
