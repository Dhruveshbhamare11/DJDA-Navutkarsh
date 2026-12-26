"""Local faster-whisper voice transcription with secret masking and temp-file cleanup."""

from __future__ import annotations

import os
import re
import tempfile
import time
from pathlib import Path
from typing import Optional

from fastapi import HTTPException

from backend.security import mask_secrets

_LANG_MAP = {
    "english": "en",
    "en": "en",
    "hindi": "hi",
    "hi": "hi",
    "marathi": "mr",
    "mr": "mr",
}

_SPOKEN_PIN_OTP_RE = re.compile(
    r"\b(pin|otp|passcode|cvv|security\s*code|verification\s*code)\b"
    r"((?:\s+(?:is|was|no|number))?[\s:=-]*)(?:\d[\s-]*){3,8}\b",
    re.IGNORECASE,
)
_SPOKEN_LONG_DIGITS_RE = re.compile(r"\b(?:\d[\s-]+){3,}\d\b")

_WHISPER_MODEL = None


def mask_transcript_secrets(text: str) -> str:
    """Mask card numbers, PINs, OTPs, and digits spoken with spaces."""
    cleaned = _SPOKEN_PIN_OTP_RE.sub(r"\1\2****", text or "")
    # Mask long space-separated digit sequences (e.g., '4 5 3 2 8 8 1 0 ...').
    def _collapse_or_mask(match: re.Match) -> str:
        digits_only = re.sub(r"\D", "", match.group(0))
        if len(digits_only) >= 4:
            return "****"
        return match.group(0)

    cleaned = _SPOKEN_LONG_DIGITS_RE.sub(_collapse_or_mask, cleaned)
    return mask_secrets(cleaned)


def normalize_language(language: Optional[str]) -> str:
    """Map English/Hindi/Marathi selection to Whisper ISO-639-1 code."""
    key = (language or "en").strip().lower()
    if key not in _LANG_MAP:
        raise HTTPException(
            status_code=400,
            detail="Unsupported language. Choose English, Hindi, or Marathi.",
        )
    return _LANG_MAP[key]


def get_whisper_model():
    """Lazy-load faster-whisper small model on CPU (int8) using local cache."""
    global _WHISPER_MODEL
    if _WHISPER_MODEL is not None:
        return _WHISPER_MODEL
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail="faster-whisper is not installed. Please type your message instead.",
        ) from exc

    _WHISPER_MODEL = WhisperModel("small", device="cpu", compute_type="int8")
    return _WHISPER_MODEL


def transcribe_audio_bytes(
    audio_bytes: bytes,
    filename: str = "recording.webm",
    language: Optional[str] = "en",
) -> dict:
    """Transcribe audio bytes locally, mask secrets, and always delete the temp file."""
    if not audio_bytes:
        raise HTTPException(
            status_code=400,
            detail="Audio recording was empty. Please try again or type your message.",
        )

    lang_code = normalize_language(language)
    suffix = Path(filename or "recording.webm").suffix or ".webm"
    tmp_path = None
    t0 = time.perf_counter()

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        model = get_whisper_model()
        segments, _info = model.transcribe(
            tmp_path,
            language=lang_code,
            beam_size=1,
            vad_filter=True,
        )
        raw_text = " ".join(seg.text.strip() for seg in segments if seg.text).strip()
        if not raw_text:
            # Retry without Silero VAD so quiet or short laptop-mic recordings are not dropped.
            segments_retry, _ = model.transcribe(
                tmp_path,
                language=lang_code,
                beam_size=1,
                vad_filter=False,
            )
            raw_text = " ".join(seg.text.strip() for seg in segments_retry if seg.text).strip()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Could not transcribe audio. Please type your message instead. ({exc})",
        ) from exc
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass

    if not raw_text:
        raise HTTPException(
            status_code=422,
            detail="No speech detected in the recording. Please type your message.",
        )

    masked = mask_transcript_secrets(raw_text)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "transcript": masked,
        "language": lang_code,
        "elapsed_ms": elapsed_ms,
    }
