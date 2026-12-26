"""Local Hindi/Marathi -> English translation and Devanagari safety helpers."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Optional

_LOCAL_TRANS_DIR = Path(__file__).resolve().parent / "translation_models"

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")

# Explicit red-word lists (theft, fraud, cheated, lost card, lost phone)
# Checked on ORIGINAL Hindi/Marathi text before translation.
HINDI_RED_WORDS: tuple[str, ...] = (
    "चोरी",
    "चुरा",
    "धोखा",
    "धोखाधड़ी",
    "फ्रॉड",
    "ठगी",
    "ठगा",
    "कार्ड खो",
    "कार्ड गुम",
    "फोन खो",
    "फोन गुम",
    "मोबाइल खो",
    "मोबाइल चोरी",
)

MARATHI_RED_WORDS: tuple[str, ...] = (
    "चोरी",
    "चोरला",
    "चोरले",
    "फसवणूक",
    "फसवले",
    "फ्रॉड",
    "कार्ड हरवले",
    "कार्ड गहाळ",
    "फोन हरवला",
    "फोन गहाळ",
    "मोबाईल हरवला",
    "मोबाईल चोरी",
)

_MODEL_NAMES = {
    "hi": "Helsinki-NLP/opus-mt-hi-en",
    "mr": "Helsinki-NLP/opus-mt-mr-en",
}

_TRANSLATORS: dict[str, tuple[object, object]] = {}


def normalize_devanagari_digits(text: str) -> str:
    """Convert Devanagari digits (०-९) to ASCII 0-9 before secret masking."""
    return (text or "").translate(_DEVANAGARI_DIGITS)


def has_devanagari(text: str) -> bool:
    """Return True if text contains any Devanagari character."""
    return bool(_DEVANAGARI_RE.search(text or ""))


def has_multilingual_red_word(text: str, language: str = "en") -> bool:
    """Check explicit Hindi/Marathi red phrases on original Devanagari text."""
    if not text:
        return False
    if language == "hi":
        return any(w in text for w in HINDI_RED_WORDS)
    if language == "mr":
        return any(w in text for w in MARATHI_RED_WORDS)
    return any(w in text for w in HINDI_RED_WORDS) or any(w in text for w in MARATHI_RED_WORDS)


def normalize_chat_language(language: Optional[str]) -> str:
    """Normalize customer-selected language to 'en', 'hi', or 'mr' (never guesses)."""
    val = (language or "en").strip().lower()
    if val in ("hindi", "hi"):
        return "hi"
    if val in ("marathi", "mr"):
        return "mr"
    return "en"


def _load_translator(lang: str):
    """Lazy-load local MarianMT tokenizer + model from local safetensors or HF cache."""
    if lang in _TRANSLATORS:
        return _TRANSLATORS[lang]
    model_name = _MODEL_NAMES[lang]
    local_dir = _LOCAL_TRANS_DIR / model_name.split("/")[-1]
    source = str(local_dir) if local_dir.is_dir() else model_name
    from transformers import MarianMTModel, MarianTokenizer

    tokenizer = MarianTokenizer.from_pretrained(source, local_files_only=True)
    model = MarianMTModel.from_pretrained(source, local_files_only=True)
    _TRANSLATORS[lang] = (tokenizer, model)
    return tokenizer, model


def translate_to_english(text: str, language: str) -> str:
    """Translate Hindi ('hi') or Marathi ('mr') text to English locally."""
    lang = normalize_chat_language(language)
    if lang not in _MODEL_NAMES:
        raise ValueError(f"Translation only supported for hi/mr, got {lang}")

    tokenizer, model = _load_translator(lang)
    encoded = tokenizer([text], return_tensors="pt", padding=True, truncation=True, max_length=256)
    generated = model.generate(**encoded, max_new_tokens=160)
    translated = tokenizer.batch_decode(generated, skip_special_tokens=True)[0].strip()
    if not translated:
        raise RuntimeError("Empty translation output")
    return translated
