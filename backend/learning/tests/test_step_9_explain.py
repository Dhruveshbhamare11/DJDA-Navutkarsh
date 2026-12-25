"""Unit tests for Step 9 Wow features: Why (word removal) and Flip It."""

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.app import post_flip, post_why
from backend.predictor import IntentPredictor
from backend.schemas import FlipRequest, WhyRequest


class TestStepNineExplain(unittest.TestCase):
    """Verify POST /why and POST /flip mask secrets and measure drops/flips."""

    def setUp(self) -> None:
        # Force mock mode so CI (without backend/model/) exercises /why and /flip instead of 503 Safe Mode.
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

    def test_why_measures_word_importance_and_masks_secrets(self) -> None:
        res = post_why(
            WhyRequest(message="My card 4111222233334444 was stolen yesterday")
        ).model_dump()
        self.assertNotIn("4111222233334444", res["message"])
        self.assertEqual(res["intent"], "lost_or_stolen_card")
        self.assertGreater(len(res["word_impacts"]), 0)
        # Removing 'stolen' should drop lost_or_stolen_card confidence in mock mode.
        stolen_item = next(item for item in res["word_impacts"] if item["word"] == "stolen")
        self.assertGreater(stolen_item["drop"], 0.0)

    def test_flip_it_detects_lane_and_intent_flip(self) -> None:
        res = post_flip(
            FlipRequest(
                original_message="My transfer has not arrived",
                edited_message="My card was stolen",
            )
        ).model_dump()
        self.assertTrue(res["intent_changed"])
        self.assertTrue(res["lane_changed"])
        self.assertTrue(res["desk_changed"])
        self.assertEqual(res["original"]["lane"], "auto")
        self.assertEqual(res["flipped"]["lane"], "red")

