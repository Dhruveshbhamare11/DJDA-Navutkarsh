"""Automated contract tests for Step 2 mock FastAPI endpoints and schemas."""

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from pydantic import ValidationError

from backend.app import (
    app,
    get_health,
    get_intents,
    get_rushhour,
    post_answer,
    post_feedback,
    post_route,
)
from backend.predictor import IntentPredictor
from backend.schemas import AnswerRequest, FeedbackRequest, RouteRequest


class TestMockAPIContract(unittest.TestCase):
    """Verify all 6 API contract endpoints and Pydantic validation rules in mock mode."""

    def setUp(self) -> None:
        self._env_patcher = patch.dict(os.environ, {"INTENTFIT_MOCK": "1"})
        self._env_patcher.start()
        self._patcher = patch(
            "backend.app.predictor",
            IntentPredictor(model_dir=Path("__nonexistent_mock_dir__")),
        )
        self._patcher.start()

    def tearDown(self) -> None:
        self._patcher.stop()
        self._env_patcher.stop()

    def test_routes_registered_on_fastapi_app(self) -> None:
        paths = {route.path for route in app.routes}
        for expected in ("/health", "/intents", "/route", "/answer", "/feedback", "/rushhour"):
            self.assertIn(expected, paths)

    def test_health_returns_mock_mode(self) -> None:
        res = get_health().model_dump()
        self.assertEqual(res["mode"], "mock")
        self.assertFalse(res["safe_mode"])

    def test_intents_returns_list(self) -> None:
        items = get_intents()
        self.assertGreater(len(items), 0)
        first = items[0].model_dump()
        self.assertIn("intent", first)
        self.assertIn("desk", first)

    def test_route_all_four_lanes(self) -> None:
        cases = [
            ("My card was stolen yesterday", "red"),
            ("I am unsure about this charge", "question"),
            ("Please connect me to a human", "human"),
            ("My transfer has not arrived", "auto"),
        ]
        for msg, expected_lane in cases:
            res = post_route(RouteRequest(message=msg)).model_dump()
            self.assertEqual(res["lane"], expected_lane)
            for key in ("intent", "desk", "reply", "options", "helper_card"):
                self.assertIn(key, res)
            if expected_lane == "question":
                self.assertGreaterEqual(len(res["options"]), 2)
                self.assertEqual(res["options"][-1]["intent"], "none_of_these")

    def test_route_masks_card_number(self) -> None:
        res = post_route(RouteRequest(message="Lost card 4111222233334444")).model_dump()
        self.assertNotIn("4111222233334444", res["helper_card"]["message"])
        self.assertIn("****", res["helper_card"]["message"])

    def test_route_rejects_over_500_chars_and_empty(self) -> None:
        with self.assertRaises(ValidationError):
            RouteRequest(message="a" * 501)
        with self.assertRaises(ValidationError):
            RouteRequest(message="   ")

    def test_answer_finalizes_route(self) -> None:
        res = post_answer(
            AnswerRequest(message="My top up failed", intent="topping_up_by_card")
        ).model_dump()
        self.assertEqual(res["intent"], "topping_up_by_card")
        self.assertEqual(res["desk"], "Top-ups")
        self.assertEqual(res["options"], [])

    def test_feedback_returns_saved(self) -> None:
        res = post_feedback(
            FeedbackRequest(message="Wrong route test", correct_intent="card_arrival")
        ).model_dump()
        self.assertEqual(res, {"status": "saved"})

    def test_rushhour_returns_replay_rows(self) -> None:
        rows = get_rushhour()
        self.assertGreater(len(rows), 0)
        row = rows[0].model_dump()
        for key in ("message", "true_desk", "baseline", "ours"):
            self.assertIn(key, row)
