"""Tests for Feature 3: Multilingual (English, Hindi, Marathi)."""

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app import app, case_store, predictor
from backend.translate import (
    has_devanagari,
    has_multilingual_red_word,
    normalize_devanagari_digits,
)


class TestMultilingual(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        case_store.reset()
        self._orig_mode = predictor.mode
        self._orig_safe = predictor.safe_mode
        self._orig_manual = predictor.manual_safe_mode
        self._orig_env = os.environ.get("INTENTFIT_MOCK")
        os.environ["INTENTFIT_MOCK"] = "1"
        predictor.mode = "mock"
        predictor.safe_mode = False
        predictor.manual_safe_mode = False

    def tearDown(self) -> None:
        predictor.mode = self._orig_mode
        predictor.safe_mode = self._orig_safe
        predictor.manual_safe_mode = self._orig_manual
        if self._orig_env is None:
            os.environ.pop("INTENTFIT_MOCK", None)
        else:
            os.environ["INTENTFIT_MOCK"] = self._orig_env

    def test_devanagari_digits_converted_and_masked(self) -> None:
        raw = "मेरा पिन ४४१२ है और कार्ड ४५३२ ८८१० २२९१ ००४४ है"
        norm = normalize_devanagari_digits(raw)
        self.assertIn("4412", norm)
        self.assertIn("4532", norm)
        with patch("backend.multilingual_pipeline.translate_to_english", return_value="My pin is 4412"):
            resp = self.client.post("/route", json={"message": raw, "language": "hi"})
        self.assertEqual(resp.status_code, 200)
        card = resp.json()["helper_card"]
        self.assertNotIn("4532", card["original_message"])
        self.assertIn("****", card["original_message"])

    def test_original_hindi_and_marathi_red_words_win_even_if_translation_fails(self) -> None:
        self.assertTrue(has_multilingual_red_word("मेरा फोन चोरी हो गया", "hi"))
        self.assertTrue(has_multilingual_red_word("माझे कार्ड हरवले आहे", "mr"))
        with patch("backend.multilingual_pipeline.translate_to_english", side_effect=RuntimeError("offline")):
            hi_resp = self.client.post("/route", json={"message": "मेरा फोन चोरी हो गया", "language": "hi"})
            mr_resp = self.client.post("/route", json={"message": "माझे कार्ड हरवले आहे", "language": "mr"})
        self.assertEqual(hi_resp.json()["lane"], "red")
        self.assertEqual(hi_resp.json()["desk"], "Fraud and security")
        self.assertEqual(mr_resp.json()["lane"], "red")
        self.assertEqual(mr_resp.json()["desk"], "Fraud and security")

    def test_translated_message_never_auto_and_shows_original_and_translation(self) -> None:
        with patch(
            "backend.multilingual_pipeline.translate_to_english",
            return_value="I sent money two hours ago and it still has not arrived",
        ):
            resp = self.client.post(
                "/route",
                json={"message": "मैंने दो घंटे पहले पैसे भेजे थे", "language": "hi"},
            )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertNotEqual(data["lane"], "auto")
        self.assertIn(data["lane"], ("question", "human"))
        self.assertEqual(data["helper_card"]["language"], "hi")
        self.assertIn("मैंने", data["helper_card"]["original_message"])
        self.assertIn("sent money", data["helper_card"]["translated_message"])

    def test_roman_hinglish_stays_with_hinglish_guard(self) -> None:
        self.assertFalse(has_devanagari("mera paisa nahi aaya bhai"))
        resp = self.client.post(
            "/route",
            json={"message": "mera paisa nahi aaya bhai", "language": "hi"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["not_understood"])
        self.assertIsNone(data["helper_card"]["translated_message"])

    def test_translation_disabled_sends_non_red_devanagari_to_human(self) -> None:
        with patch("backend.multilingual_pipeline.is_feature_enabled", return_value=False):
            resp = self.client.post(
                "/route",
                json={"message": "माझा पिन बदलायचा आहे", "language": "mr"},
            )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["lane"], "human")

    def test_answer_none_of_these_returns_hindi_reply(self) -> None:
        resp = self.client.post(
            "/answer",
            json={
                "message": "मैंने दो घंटे पहले पैसे भेजे थे",
                "intent": "none_of_these",
                "language": "hi",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["lane"], "human")
        self.assertIn("सहायता विशेषज्ञ", resp.json()["reply"])


if __name__ == "__main__":
    unittest.main()
