"""Gemini API fallback for general questions outside the 77 BANKING77 intents."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import httpx

_ROOT_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
_DEFAULT_MODEL = "gemini-2.5-flash"
_TIMEOUT_SECS = 6.0

_SYSTEM_PROMPT = (
    "You are IntentFit, a warm, concise, humanized banking & general support assistant. "
    "Answer the user's question clearly in 2-4 natural sentences. "
    "Never ask for PINs, OTPs, CVVs, passwords, or full card numbers. "
    "Never invent specific bank phone numbers, branch hours, or promise refunds/timelines. "
    "For cyber fraud in India, mention helpline 1930."
)


def _read_env_file() -> dict[str, str]:
    """Read key=value pairs from repo-root .env without external dependencies."""
    values: dict[str, str] = {}
    if not _ROOT_ENV_PATH.is_file():
        return values
    try:
        for raw_line in _ROOT_ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            values[k.strip()] = v.strip().strip('"').strip("'")
    except Exception:
        return {}
    return values


def _load_keys() -> tuple[list[str], str]:
    """Collect up to 5 fallback keys from environment or .env without exposing them."""
    file_env = _read_env_file()
    model = os.getenv("GEMINI_MODEL") or file_env.get("GEMINI_MODEL") or _DEFAULT_MODEL

    keys: list[str] = []
    comma_keys = os.getenv("GEMINI_API_KEYS") or file_env.get("GEMINI_API_KEYS") or ""
    for item in comma_keys.split(","):
        cleaned = item.strip()
        if cleaned and not cleaned.startswith("your_"):
            keys.append(cleaned)

    for var_name in (
        "GEMINI_API_KEY",
        "GEMINI_API_KEY_1",
        "GEMINI_API_KEY_2",
        "GEMINI_API_KEY_3",
        "GEMINI_API_KEY_4",
        "GEMINI_API_KEY_5",
    ):
        val = (os.getenv(var_name) or file_env.get(var_name) or "").strip()
        if val and not val.startswith("your_") and val not in keys:
            keys.append(val)

    return keys, model


class GeminiFallbackClient:
    """Rotates seamlessly across configured Gemini API keys on quota/rate-limit errors."""

    def __init__(self) -> None:
        self._current_idx: int = 0

    def ask(self, masked_message: str) -> Optional[str]:
        """Return a Gemini answer for non-77-intent questions, or None if unavailable."""
        keys, model = _load_keys()
        if not keys:
            return None

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": _SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": masked_message}]}],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 220},
        }

        total = len(keys)
        start = self._current_idx % total
        for offset in range(total):
            idx = (start + offset) % total
            key = keys[idx]
            try:
                resp = httpx.post(
                    url,
                    headers={"Content-Type": "application/json", "x-goog-api-key": key},
                    json=payload,
                    timeout=_TIMEOUT_SECS,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    text = (
                        data.get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                        .strip()
                    )
                    if text:
                        self._current_idx = idx
                        return text
                # Rotate immediately on rate limit (429), auth/quota (401/403), or server errors.
                continue
            except Exception:
                # Never surface raw key or network trace; silently try the next fallback key.
                continue
        return None


_DEFAULT_GEMINI_CLIENT = GeminiFallbackClient()


def ask_gemini_fallback(masked_message: str) -> Optional[str]:
    """Query the shared 5-key rotating Gemini fallback client."""
    return _DEFAULT_GEMINI_CLIENT.ask(masked_message)
