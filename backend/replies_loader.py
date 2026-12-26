"""Loader for Person 4's testing/replies.json with safe caring fallbacks (Step 5)."""

from __future__ import annotations

import json
from pathlib import Path

# Default location authored by Person 4.
_DEFAULT_REPLIES_PATH = Path(__file__).resolve().parent.parent / "testing" / "replies.json"


class RepliesStore:
    """Loads pre-written replies and question labels from replies.json."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or _DEFAULT_REPLIES_PATH
        self.replies: dict[str, str] = {}
        self.questions: dict[str, str] = {}
        self.reload()

    def reload(self) -> None:
        """Read replies.json if present; tolerate missing or partial files."""
        self.replies = {}
        self.questions = {}
        # Skip gracefully if Person 4 has not pushed replies.json yet.
        if not self.path.is_file():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                # Support nested {"replies": ..., "questions": ...} format.
                if "replies" in data and isinstance(data["replies"], dict):
                    self.replies = {str(k): str(v) for k, v in data["replies"].items()}
                if "questions" in data and isinstance(data["questions"], dict):
                    self.questions = {str(k): str(v) for k, v in data["questions"].items()}
                # Also support flat {intent: {"reply": ..., "label": ...}} format.
                for key, val in data.items():
                    if key in ("replies", "questions"):
                        continue
                    if isinstance(val, str):
                        self.replies[str(key)] = val
                    elif isinstance(val, dict):
                        if "reply" in val:
                            self.replies[str(key)] = str(val["reply"])
                        if "label" in val:
                            self.questions[str(key)] = str(val["label"])
        except Exception:
            # Clear partial state so corrupted JSON never serves broken text.
            self.replies = {}
            self.questions = {}

    def get_reply(self, intent: str, lane: str, desk: str, is_mock: bool = False) -> str:
        """Return a caring reply from replies.json or a safe fallback (never promises refunds/times)."""
        # Prefix fallback replies with [SAMPLE] when running without real model/replies.
        prefix = "[SAMPLE] " if is_mock and not self.replies else ""
        if lane == "red":
            return self.replies.get(
                intent,
                f"{prefix}We are treating this as urgent for your account safety. "
                "A security specialist is reviewing your message right now.",
            )
        if lane == "question":
            return f"{prefix}Just to make sure we send this to the right team, which one fits best?"
        if lane == "human":
            return (
                f"{prefix}Thank you for reaching out. A support team member will review "
                "your message and assist you shortly."
            )
        return self.replies.get(
            intent,
            f"{prefix}We have routed your message to our {desk} team so they can assist you.",
        )

    def get_question_label(self, intent: str) -> str:
        """Return a customer-friendly button label for a clarifying question option."""
        return self.questions.get(intent, intent.replace("_", " ").capitalize())

