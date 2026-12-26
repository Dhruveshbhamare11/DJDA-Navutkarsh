"""Unit tests for 5-key rotating Gemini fallback (offline-safe, zero real keys)."""

import os
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

from backend.app import post_route
from backend.gemini_fallback import GeminiFallbackClient
from backend.predictor import IntentPredictor
from backend.schemas import RouteRequest


class TestGeminiFallback(unittest.TestCase):
    """Verify key rotation, graceful failure, and strict 77-intent/red priority."""

    def setUp(self) -> None:
        # Force deterministic mock mode so CI (without backend/model/) does not enter Safe Mode.
        self._env_patcher = patch.dict(os.environ, {"INTENTFIT_MOCK": "1"})
        self._env_patcher.start()
        self._pred_patcher = patch(
            "backend.app.predictor",
            IntentPredictor(model_dir=Path("__nonexistent_mock_dir__")),
        )
        self._pred_patcher.start()

    def tearDown(self) -> None:
        self._pred_patcher.stop()
        self._env_patcher.stop()

    def test_rotates_to_next_key_on_rate_limit(self) -> None:
        client = GeminiFallbackClient()
        resp_429 = MagicMock(status_code=429)
        resp_200 = MagicMock(status_code=200)
        resp_200.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "Compound interest is interest on interest."}]}}]
        }

        with patch.dict(
            os.environ,
            {
                "GEMINI_API_KEY_1": "fake-key-1",
                "GEMINI_API_KEY_2": "fake-key-2",
                "GEMINI_API_KEY_3": "fake-key-3",
            },
            clear=False,
        ):
            with patch("backend.gemini_fallback.httpx.post", side_effect=[resp_429, resp_200]) as mock_post:
                reply = client.ask("what is compound interest?")
                self.assertEqual(reply, "Compound interest is interest on interest.")
                self.assertEqual(mock_post.call_count, 2)
                self.assertEqual(client._current_idx, 1)

    def test_all_keys_failing_returns_none_safely(self) -> None:
        client = GeminiFallbackClient()
        with patch.dict(os.environ, {"GEMINI_API_KEY_1": "fake-key-1", "GEMINI_API_KEY_2": "fake-key-2"}):
            with patch("backend.gemini_fallback.httpx.post", side_effect=RuntimeError("network down")):
                self.assertIsNone(client.ask("random question"))

    def test_trained_77_intents_and_red_never_call_gemini(self) -> None:
        with patch("backend.pipeline.ask_gemini_fallback") as mock_gem:
            r_transfer = post_route(RouteRequest(message="My transfer has not arrived"))
            self.assertEqual(r_transfer.intent, "transfer_not_received_by_recipient")
            r_red = post_route(RouteRequest(message="someone stole my card"))
            self.assertEqual(r_red.lane, "red")
            mock_gem.assert_not_called()

    def test_non_77_low_confidence_uses_gemini_fallback(self) -> None:
        low_probs = {"card_arrival": 0.22, "top_up_failed": 0.20}
        with patch("backend.app.predictor.predict_probs", return_value=low_probs):
            with patch("backend.pipeline.ask_gemini_fallback", return_value="SIP lets you invest monthly in mutual funds.") as mock_gem:
                res = post_route(RouteRequest(message="can you explain how mutual fund sip works"))
                mock_gem.assert_called_once()
                self.assertIn("mutual funds", res.reply)
