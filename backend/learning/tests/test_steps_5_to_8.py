"""Unit tests for Steps 5-8 (replies loader, predictor, feedback CSV, Harm Score)."""

import csv
import json
import tempfile
import unittest
from pathlib import Path

from backend.harm_score import compute_harm_points, load_rushhour_rows
from backend.predictor import IntentPredictor
from backend.replies_loader import RepliesStore
from backend.storage import save_masked_feedback


class TestStepsFiveToEight(unittest.TestCase):
    """Verify replies.json loading, model fallback, masked CSV logging, and Harm Score."""

    def test_replies_store_loads_json_and_falls_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rfile = Path(tmp) / "replies.json"
            rfile.write_text(
                json.dumps(
                    {
                        "replies": {"card_arrival": "Your card is on the way."},
                        "questions": {"topping_up_by_card": "Adding money failed"},
                    }
                ),
                encoding="utf-8",
            )
            store = RepliesStore(path=rfile)
            self.assertEqual(store.get_reply("card_arrival", "auto", "Cards"), "Your card is on the way.")
            self.assertEqual(store.get_question_label("topping_up_by_card"), "Adding money failed")
            self.assertIn("Transfers", store.get_reply("unknown_intent", "auto", "Transfers"))

    def test_predictor_defaults_to_mock_when_model_dir_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pred = IntentPredictor(model_dir=Path(tmp) / "missing_model")
            self.assertEqual(pred.mode, "mock")
            probs = pred.predict_probs("My card was stolen")
            self.assertIn("lost_or_stolen_card", probs)

    def test_save_masked_feedback_never_writes_raw_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "corrections.csv"
            masked = save_masked_feedback(
                "My card 4111 2222 3333 4444 and PIN 1234 failed",
                "declined_card_payment",
                csv_path=csv_path,
            )
            self.assertNotIn("4111", masked)
            self.assertNotIn("1234", masked)
            content = csv_path.read_text(encoding="utf-8")
            self.assertNotIn("4111", content)
            self.assertNotIn("1234", content)
            with csv_path.open("r", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["correct_intent"], "declined_card_payment")

    def test_compute_harm_points_all_rules(self) -> None:
        # 1. Fraud missed -> 10.0; Fraud caught -> 0.0
        self.assertEqual(compute_harm_points("Fraud and security", "Cards", lane="auto"), 10.0)
        self.assertEqual(compute_harm_points("Fraud and security", "Fraud and security", lane="red"), 0.0)
        self.assertEqual(compute_harm_points("Fraud and security", "Fraud and security", lane="baseline"), 0.0)
        # 2. Question missing vs present
        self.assertEqual(
            compute_harm_points("Top-ups", "Top-ups", lane="question", true_intent="top_up_failed", option_intents=["a", "b"]),
            3.5,
        )
        self.assertEqual(
            compute_harm_points("Top-ups", "Top-ups", lane="question", true_intent="top_up_failed", option_intents=["top_up_failed", "b"]),
            0.5,
        )
        # 3. False red / human -> 1.0
        self.assertEqual(compute_harm_points("Cards", "Fraud and security", lane="red"), 1.0)
        self.assertEqual(compute_harm_points("Cards", "Cards", lane="human"), 1.0)
        # 4. Auto wrong vs correct -> 3.0 vs 0.0
        self.assertEqual(compute_harm_points("Transfers", "Cards", lane="auto"), 3.0)
        self.assertEqual(compute_harm_points("Transfers", "Transfers", lane="auto"), 0.0)

    def test_load_rushhour_from_csv_masks_and_scores(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "rush_hour.csv"
            with csv_path.open("w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(
                    ["message", "true_desk", "true_intent", "baseline_desk", "ours_lane", "ours_desk", "option_intents"]
                )
                writer.writerow(
                    ["Card 4111222233334444 stolen", "Fraud and security", "lost_or_stolen_card", "Cards", "red", "Fraud and security", ""]
                )
            rows = load_rushhour_rows(csv_path=csv_path)
            self.assertEqual(len(rows), 1)
            self.assertNotIn("4111222233334444", rows[0]["message"])
            self.assertEqual(rows[0]["baseline"]["points"], 10.0)
            self.assertEqual(rows[0]["ours"]["points"], 0.0)

