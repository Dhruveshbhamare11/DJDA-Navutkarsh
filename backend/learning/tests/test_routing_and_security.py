"""Unit tests for Step 3 (CORS) and Step 4 (Secret Hider, Desk Map, Lane Rules)."""

import unittest

from backend.app import app
from backend.routing import build_shortlist, choose_lane, get_desk
from backend.security import mask_secrets


class TestSecurityAndRouting(unittest.TestCase):
    """Verify Secret Hider, 8-desk mapping, and 5-step lane rules."""

    def test_mask_secrets_hides_card_pin_and_otp(self) -> None:
        raw = "My card 4111-2222-3333-4444 failed, my PIN is 1234 and OTP was 987654"
        masked = mask_secrets(raw)
        self.assertNotIn("4111", masked)
        self.assertNotIn("1234", masked)
        self.assertNotIn("987654", masked)
        self.assertIn("****", masked)

    def test_get_desk_maps_all_eight_desks(self) -> None:
        cases = {
            "lost_or_stolen_card": "Fraud and security",
            "topping_up_by_card": "Top-ups",
            "transfer_not_received_by_recipient": "Transfers",
            "declined_cash_withdrawal": "Cash and ATM",
            "exchange_rate": "Currency exchange",
            "request_refund": "Card payments and refunds",
            "verify_my_identity": "Account and identity",
            "card_arrival": "Cards",
        }
        for intent, expected_desk in cases.items():
            self.assertEqual(get_desk(intent), expected_desk)

    def test_lane_rule_red_triggers_on_fraud_prob_or_keyword(self) -> None:
        probs = {"transfer_timing": 0.75, "compromised_card": 0.21}
        res = choose_lane("Money missing", probs)
        self.assertEqual(res["lane"], "red")
        self.assertEqual(res["urgency"], "high")
        self.assertEqual(res["desk"], "Fraud and security")

        res_kw = choose_lane("I think this is a scam", {"card_arrival": 0.95})
        self.assertEqual(res_kw["lane"], "red")

        res_stole = choose_lane("Someone stole my card", {"transfer_timing": 0.95})
        self.assertEqual(res_stole["lane"], "red")

    def test_lane_rule_human_on_low_prob_or_large_shortlist(self) -> None:
        low_probs = {"card_arrival": 0.25, "pin_change": 0.20}
        self.assertEqual(choose_lane("Help", low_probs)["lane"], "human")

        wide_probs = {f"card_issue_{i}": 0.40 for i in range(6)}
        self.assertEqual(len(build_shortlist(wide_probs, qhat=0.65)), 6)
        self.assertEqual(choose_lane("Card problem", wide_probs, qhat=0.65)["lane"], "human")

    def test_lane_rule_auto_and_question(self) -> None:
        auto_probs = {"card_arrival": 0.92, "card_delivery_estimate": 0.05}
        self.assertEqual(choose_lane("Where is my card?", auto_probs)["lane"], "auto")

        q_probs = {"topping_up_by_card": 0.45, "declined_card_payment": 0.40}
        q_res = choose_lane("Payment failed", q_probs, qhat=0.65)
        self.assertEqual(q_res["lane"], "question")
        self.assertEqual(len(q_res["shortlist"]), 2)

    def test_cors_middleware_registered(self) -> None:
        middleware_names = [m.cls.__name__ for m in app.user_middleware]
        self.assertIn("CORSMiddleware", middleware_names)

