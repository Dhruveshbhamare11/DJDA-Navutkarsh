"""Unit tests for Phase 2 Hinglish / out-of-vocabulary language guard."""

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.app import post_answer, post_route
from backend.language_guard import check_language_guard
from backend.predictor import IntentPredictor
from backend.schemas import AnswerRequest, RouteRequest


class TestLanguageGuard(unittest.TestCase):
    """Verify Devanagari, Roman Hindi, >60% OOV, Hinglish red words, and desk:* answers."""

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

    def test_devanagari_triggers_not_understood(self) -> None:
        res = check_language_guard("मेरा पैसा कट गया")
        self.assertTrue(res["not_understood"])
        route = post_route(RouteRequest(message="मेरा पैसा कट गया"))
        self.assertEqual(route.lane, "question")
        self.assertTrue(route.not_understood)
        self.assertEqual(len(route.options), 5)

    def test_roman_hindi_triggers_not_understood_and_bilingual_buttons(self) -> None:
        route = post_route(RouteRequest(message="paise bheje abhi tak nahi pahunche"))
        self.assertEqual(route.lane, "question")
        self.assertTrue(route.not_understood)
        self.assertTrue(any(opt.intent == "desk:Transfers" for opt in route.options))

    def test_hinglish_red_phrase_wins_over_not_understood(self) -> None:
        route = post_route(RouteRequest(message="mera phone kho gaya aur chori ho gaya"))
        self.assertEqual(route.lane, "red")
        self.assertEqual(route.desk, "Fraud and security")

    def test_oov_above_60_percent_triggers_not_understood(self) -> None:
        res = check_language_guard("blarg zxcv qwer tyui")
        self.assertTrue(res["not_understood"])

    def test_normal_english_does_not_trigger(self) -> None:
        res = check_language_guard("My card payment was declined at the supermarket")
        self.assertFalse(res["not_understood"])

    def test_answer_accepts_desk_intents(self) -> None:
        t = post_answer(AnswerRequest(message="paise bheje", intent="desk:Transfers"))
        self.assertEqual(t.lane, "human")
        self.assertEqual(t.desk, "Transfers")
        self.assertEqual(t.intent, "desk:Transfers")

        f = post_answer(AnswerRequest(message="card kho gaya", intent="desk:Fraud and security"))
        self.assertEqual(f.lane, "red")
        self.assertEqual(f.desk, "Fraud and security")

        h = post_answer(AnswerRequest(message="kuch aur", intent="desk:Human"))
        self.assertEqual(h.lane, "human")
        self.assertEqual(h.desk, "Cards")
