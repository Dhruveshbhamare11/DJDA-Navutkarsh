"""Unit tests for Phase 3 RBI Protection Clock."""

from datetime import date
import unittest

from backend.app import post_protection, post_route
from backend.protection import compute_protection
from backend.schemas import ProtectionRequest, RouteRequest


class TestProtectionClock(unittest.TestCase):
    """Verify pre-2027 working-day rules, 2027 calendar-day rules, and edge cases."""

    def test_alert_24_dec_2026_with_25_dec_holiday_gives_30_dec_2026(self) -> None:
        # 24 Dec (Thu) not counted; 25 Dec holiday; 26 Dec 4th Sat; 27 Dec Sun;
        # working days: 28 (1), 29 (2), 30 (3) -> 2026-12-30.
        res = compute_protection(
            transaction_date="2026-12-24",
            alert_date="2026-12-24",
            today=date(2026, 12, 25),
        )
        self.assertEqual(res["deadline"], "2026-12-30")
        self.assertEqual(res["days_left"], 5)

    def test_tx_1_jan_2027_gives_6_jan_2027(self) -> None:
        res = compute_protection(
            transaction_date="2027-01-01",
            alert_date="2027-01-01",
            today=date(2027, 1, 2),
        )
        self.assertEqual(res["deadline"], "2027-01-06")
        self.assertEqual(res["days_left"], 4)
        self.assertIn("1930", " ".join(res["steps"]))

    def test_unknown_dates_and_passed_deadline_say_report_now(self) -> None:
        unk = compute_protection()
        self.assertEqual(unk["headline"], "Report now")

        passed = compute_protection(
            transaction_date="2026-12-01",
            alert_date="2026-12-01",
            today=date(2026, 12, 25),
        )
        self.assertEqual(passed["status"], "passed_report_now")
        self.assertIn("report now", passed["headline"].lower())

    def test_protection_attached_only_to_red_lane_and_endpoint_works(self) -> None:
        red = post_route(RouteRequest(message="My card was stolen"))
        self.assertEqual(red.lane, "red")
        self.assertIsNotNone(red.protection)
        self.assertIn("Estimate only", red.protection["disclaimer"])

        auto = post_route(RouteRequest(message="I want to activate my card"))
        self.assertNotEqual(auto.lane, "red")
        self.assertIsNone(auto.protection)

        ep = post_protection(ProtectionRequest(transaction_date="2027-01-01"))
        self.assertEqual(ep["deadline"], "2027-01-06")
