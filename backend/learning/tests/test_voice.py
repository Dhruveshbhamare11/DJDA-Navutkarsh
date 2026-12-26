"""Tests for Feature 2: Voice input (/transcribe, digit-space masking, cleanup, flag)."""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import app
from backend.voice import mask_transcript_secrets, transcribe_audio_bytes


class _FakeWhisperModel:
    def __init__(self, text: str) -> None:
        self._text = text
        self.seen_path = None
        self.seen_lang = None

    def transcribe(self, path, language="en", beam_size=1, vad_filter=True):
        self.seen_path = path
        self.seen_lang = language
        if not self._text:
            return [], None
        return [SimpleNamespace(text=self._text)], None


class TestVoiceInput(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_masks_digits_spoken_with_spaces(self) -> None:
        masked_pin = mask_transcript_secrets("My pin is 4 4 1 2 please check")
        self.assertIn("****", masked_pin)
        self.assertNotIn("4 4 1 2", masked_pin)

        masked_card = mask_transcript_secrets("My card 4 5 3 2 8 8 1 0 2 2 9 1 0 0 4 4 was declined")
        self.assertIn("****", masked_card)
        self.assertNotIn("4 5 3 2", masked_card)

    def test_transcribe_masks_and_deletes_temp_audio(self) -> None:
        fake = _FakeWhisperModel("Someone stole my card and pin is 9 8 7 6")
        with patch("backend.voice.get_whisper_model", return_value=fake):
            result = transcribe_audio_bytes(b"RIFF0000WAVEfmt ", filename="sample.wav", language="English")
        self.assertEqual(result["language"], "en")
        self.assertIn("****", result["transcript"])
        self.assertNotIn("9 8 7 6", result["transcript"])
        self.assertIsNotNone(fake.seen_path)
        self.assertFalse(os.path.exists(fake.seen_path))

    def test_empty_transcription_returns_422_and_deletes_file(self) -> None:
        fake = _FakeWhisperModel("")
        with patch("backend.voice.get_whisper_model", return_value=fake):
            resp = self.client.post(
                "/transcribe",
                files={"audio": ("voice.webm", b"webm-bytes", "audio/webm")},
                data={"language": "hi"},
            )
        self.assertEqual(resp.status_code, 422)
        self.assertIn("type", resp.json()["detail"].lower())
        self.assertFalse(os.path.exists(fake.seen_path))

    def test_feature_flag_disables_transcribe(self) -> None:
        with patch("backend.app.is_feature_enabled", return_value=False):
            resp = self.client.post(
                "/transcribe",
                files={"audio": ("voice.webm", b"webm-bytes", "audio/webm")},
                data={"language": "en"},
            )
            self.assertEqual(resp.status_code, 503)


if __name__ == "__main__":
    unittest.main()
