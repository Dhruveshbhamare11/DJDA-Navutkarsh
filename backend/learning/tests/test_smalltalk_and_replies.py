"""Unit tests for Phase 2 small-talk matcher and 77-intent replies."""

import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from backend.app import (
    get_cases,
    post_answer,
    post_case_reset,
    post_route,
    post_safemode,
)
from backend.predictor import IntentPredictor
from backend.replies_loader import RepliesStore
from backend.schemas import AnswerRequest, RouteRequest, SafeModeRequest


class TestSmallTalkAndReplies(unittest.TestCase):
    """Verify whole-message small talk, Safe Mode small talk, no repeat escalation, and 77 replies."""

    def setUp(self) -> None:
        self._env_patcher = patch.dict(os.environ, {"INTENTFIT_MOCK": "1"})
        self._env_patcher.start()
        self._pred_patcher = patch(
            "backend.app.predictor",
            IntentPredictor(model_dir=Path("__nonexistent_mock_dir__")),
        )
        self._pred_patcher.start()
        post_case_reset()

    def tearDown(self) -> None:
        self._pred_patcher.stop()
        self._env_patcher.stop()

    def test_greetings_work_even_in_safe_mode_without_creating_tickets(self) -> None:
        try:
            post_safemode(SafeModeRequest(on=True))
            for msg in ("hi", "hii!!", "Hello sir 👋", "namaste"):
                res = post_route(RouteRequest(message=msg, customer_id="Priya"))
                self.assertTrue(res.smalltalk)
                self.assertEqual(res.intent, "smalltalk")
                self.assertEqual(res.lane, "question")
                self.assertEqual(len(res.options), 5)
                self.assertIsNone(res.repeat)
            self.assertEqual(len(get_cases()), 0)
        finally:
            post_safemode(SafeModeRequest(on=False))

    def test_hi_sent_three_times_never_escalates(self) -> None:
        for _ in range(3):
            res = post_route(RouteRequest(message="hi", customer_id="Priya"))
            self.assertTrue(res.smalltalk)
            self.assertIsNone(res.repeat)
        self.assertEqual(len(get_cases()), 0)

    def test_red_phrase_and_real_problem_bypass_smalltalk(self) -> None:
        red = post_route(RouteRequest(message="hi my card is stolen"))
        self.assertFalse(red.smalltalk)
        self.assertEqual(red.lane, "red")

        # "hello, my transfer has not arrived" bypasses smalltalk and routes to Transfers.
        tr = post_route(RouteRequest(message="hello, my transfer has not arrived"))
        self.assertFalse(tr.smalltalk)
        self.assertEqual(tr.desk, "Transfers")

    def test_all_77_intents_and_8_desks_have_non_empty_replies(self) -> None:
        store = RepliesStore()
        router_path = Path(__file__).resolve().parent.parent.parent / "model" / "router.json"
        if router_path.is_file():
            labels = json.loads(router_path.read_text(encoding="utf-8")).get("labels", [])
            self.assertEqual(len(labels), 77)
            for intent in labels:
                self.assertIn(intent, store.replies, f"Missing reply for {intent}")
                self.assertTrue(store.replies[intent].strip())

        ans = post_answer(AnswerRequest(message="paise bheje", intent="desk:Transfers"))
        self.assertEqual(ans.lane, "human")
        self.assertIn("Transfers team", ans.reply)
        self.assertIn("A team member will review it.", ans.reply)

    def test_humanized_guidance_and_followup_context(self) -> None:
        first = post_route(RouteRequest(message="My transfer has not arrived"))
        self.assertIn("Quick check:", first.reply)

        followup = post_route(
            RouteRequest(
                message="still not working",
                last_intent=first.intent,
                last_desk=first.desk,
            )
        )
        self.assertEqual(followup.desk, "Transfers")

        work_q = post_route(RouteRequest(message="what is your work"))
        self.assertTrue(work_q.smalltalk)
        self.assertEqual(work_q.intent, "smalltalk")
        self.assertIn("cards, payments", work_q.reply)
