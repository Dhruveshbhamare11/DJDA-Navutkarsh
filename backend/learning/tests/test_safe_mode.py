"""Unit tests for Phase 1 Safe Mode (missing model, timeout, /safemode, /why 503)."""

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import get_health, post_answer, post_flip, post_route, post_safemode, post_why
from backend.predictor import IntentPredictor
from backend.schemas import (
    AnswerRequest,
    FlipRequest,
    RouteRequest,
    SafeModeRequest,
    WhyRequest,
)


class TestSafeMode(unittest.TestCase):
    """Verify Safe Mode activates on failures/timeouts and never falls back to mock."""

    def test_missing_model_activates_safe_mode_not_mock(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pred = IntentPredictor(model_dir=Path(tmp) / "missing")
            self.assertTrue(pred.is_safe_mode)
            self.assertNotEqual(pred.mode, "mock")

    def test_mock_only_when_env_flag_set(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"INTENTFIT_MOCK": "1"}):
                pred = IntentPredictor(model_dir=Path(tmp) / "missing")
                self.assertEqual(pred.mode, "mock")
                self.assertFalse(pred.is_safe_mode)

    def test_safemode_toggle_and_routes(self) -> None:
        try:
            sm_on = post_safemode(SafeModeRequest(on=True))
            self.assertTrue(sm_on.safe_mode)
            self.assertTrue(get_health().safe_mode)

            # Red words still go to red; normal goes to human; secrets masked.
            red = post_route(RouteRequest(message="My card 4111222233334444 was stolen"))
            self.assertEqual(red.lane, "red")
            self.assertEqual(red.desk, "Fraud and security")
            self.assertEqual(red.intent, "unknown")
            self.assertTrue(red.safe_mode)
            self.assertNotIn("4111222233334444", red.helper_card.message)

            hum = post_route(RouteRequest(message="Where is my card?"))
            self.assertEqual(hum.lane, "human")
            self.assertEqual(hum.intent, "unknown")
            self.assertTrue(hum.safe_mode)
            self.assertIn("Safe Mode", hum.helper_card.reason)

            # /answer must still work in Safe Mode.
            ans = post_answer(AnswerRequest(message="Where is my card?", intent="card_arrival"))
            self.assertEqual(ans.lane, "auto")
            self.assertEqual(ans.intent, "card_arrival")

            # /why and /flip must return 503 in Safe Mode.
            with self.assertRaises(HTTPException) as ctx_why:
                post_why(WhyRequest(message="Where is my card?"))
            self.assertEqual(ctx_why.exception.status_code, 503)

            with self.assertRaises(HTTPException) as ctx_flip:
                post_flip(FlipRequest(original_message="top up pending", edited_message="top up failed"))
            self.assertEqual(ctx_flip.exception.status_code, 503)
        finally:
            post_safemode(SafeModeRequest(on=False))

    def test_prediction_timeout_triggers_safe_mode_without_500(self) -> None:
        with patch("backend.app.predictor.predict_probs", side_effect=RuntimeError("Prediction timed out (> 5.0s)")):
            res = post_route(RouteRequest(message="Where is my transfer?"))
            self.assertTrue(res.safe_mode)
            self.assertEqual(res.lane, "human")
            self.assertEqual(res.intent, "unknown")

    def test_single_failure_does_not_stick_global_safe_mode_and_3_failures_recover(self) -> None:
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("INTENTFIT_MOCK", None)
            pred = IntentPredictor(model_dir=Path("__missing__"))
            # Simulate a loaded model so we can test failure counting & 30s recovery.
            pred.model = object()
            pred.tokenizer = object()
            pred.safe_mode = False
            pred.safe_reason = ""

            with patch.object(pred, "_run_model_forward", side_effect=RuntimeError("boom")):
                with self.assertRaises(RuntimeError):
                    pred.predict_probs("Where is my card?")
                self.assertFalse(pred.is_safe_mode)
                self.assertEqual(pred.consecutive_failures, 1)

                with self.assertRaises(RuntimeError):
                    pred.predict_probs("Where is my card?")
                self.assertFalse(pred.is_safe_mode)

                with self.assertRaises(RuntimeError):
                    pred.predict_probs("Where is my card?")
                self.assertTrue(pred.is_safe_mode)
                self.assertIn("3 consecutive", pred.safe_reason)

            # Before 30s elapsed, recovery does not run; after 30s, a good prediction recovers.
            pred._last_recovery_attempt = time.monotonic() - 31.0
            with patch.object(pred, "_run_model_forward", return_value={"card_arrival": 0.95}):
                probs = pred.predict_probs("Where is my card?")
                self.assertEqual(probs["card_arrival"], 0.95)
                self.assertFalse(pred.is_safe_mode)
                self.assertEqual(pred.consecutive_failures, 0)
                self.assertEqual(pred.safe_reason, "")
