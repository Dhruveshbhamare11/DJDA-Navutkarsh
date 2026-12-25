"""Hinglish and out-of-vocabulary language guard (Phase 2)."""

import json
from pathlib import Path
import re

_KNOWN_WORDS_PATH = Path(__file__).resolve().parent / "known_words.json"

# Roman Hindi words that do not collide with common English banking words.
ROMAN_HINDI_WORDS: frozenset[str] = frozenset(
    {
        "mera",
        "meri",
        "mere",
        "paise",
        "paisa",
        "nahi",
        "nhi",
        "kat",
        "gaya",
        "gaye",
        "gayi",
        "kho",
        "chori",
        "chura",
        "liya",
        "dhokha",
        "kyu",
        "kyun",
        "abhi",
        "wapas",
        "bheje",
        "bheja",
        "pahunche",
        "pahuncha",
        "kuch",
        "aur",
        "bhai",
        "yaar",
        "karo",
        "hua",
        "hui",
        "madad",
        "khata",
        "hai",
        "hain",
        "kya",
    }
)

# Bilingual topic buttons shown when not_understood is True (never auto-routed).
BILINGUAL_TOPIC_OPTIONS: list[dict[str, str]] = [
    {"intent": "desk:Transfers", "label": "Paise bheje, pahunche nahi / Money not received"},
    {"intent": "desk:Top-ups", "label": "Top-up problem"},
    {"intent": "desk:Cash and ATM", "label": "ATM / cash problem"},
    {"intent": "desk:Fraud and security", "label": "Card ya phone kho gaya / Lost card or phone"},
    {"intent": "desk:Human", "label": "Kuch aur / Something else"},
]

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")


def _load_known_words() -> frozenset[str]:
    """Load training vocabulary from known_words.json with safe empty fallback."""
    try:
        if _KNOWN_WORDS_PATH.is_file():
            data = json.loads(_KNOWN_WORDS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return frozenset(str(w).lower() for w in data)
    except Exception:
        pass
    return frozenset()


_KNOWN_WORDS = _load_known_words()


def check_language_guard(masked_message: str) -> dict:
    """Detect Devanagari, >=2 Roman Hindi words, or >=3 words with >60% unknown tokens."""
    try:
        text = str(masked_message or "")
        if _DEVANAGARI_RE.search(text):
            return {"not_understood": True, "reason": "Devanagari script detected; asking topic."}

        words = re.findall(r"[a-z]{2,}", text.lower())
        if not words:
            return {"not_understood": False, "reason": ""}

        hindi_hits = sum(1 for w in words if w in ROMAN_HINDI_WORDS)
        if hindi_hits >= 2:
            return {"not_understood": True, "reason": "Hinglish / Roman Hindi detected; asking topic."}

        if _KNOWN_WORDS and len(words) >= 3:
            unknown = sum(1 for w in words if w not in _KNOWN_WORDS)
            if (unknown / len(words)) > 0.60:
                return {
                    "not_understood": True,
                    "reason": "More than 60% unknown words; asking topic.",
                }
        return {"not_understood": False, "reason": ""}
    except Exception:
        # Fail safe without crashing routing.
        return {"not_understood": False, "reason": ""}
