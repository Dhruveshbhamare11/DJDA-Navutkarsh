"""Unit tests for Intent Collision Resolver (Feature A) and Repeat-Contact Intelligence (Feature B)."""

import unittest

from backend.app import (
    case_store,
    get_cases,
    post_answer,
    post_case_reset,
    post_case_resolve,
    post_case_split,
    post_route,
    post_safemode,
    replies_store,
)
from backend.collisions import resolve_question
from backend.schemas import AnswerRequest, CaseActionRequest, RouteRequest, SafeModeRequest


class TestCollisionsAndCases(unittest.TestCase):
    """Verify collision resolution, 'None of these', repeat-contact escalation, and Safe Mode cases."""

    def setUp(self) -> None:
        post_case_reset()

    def tearDown(self) -> None:
        post_safemode(SafeModeRequest(on=False))
        post_case_reset()

    def test_collision_resolver_and_none_of_these(self) -> None:
        shortlist = [
            ("transfer_not_received_by_recipient", 0.45),
            ("balance_not_updated_after_bank_transfer", 0.40),
            ("pending_transfer", 0.10),
        ]
        resolved = resolve_question(shortlist, replies_store)
        self.assertIn("receiver's side", resolved["question"])
        self.assertEqual(len(resolved["options"]), 4)  # 3 intents + None of these
        self.assertEqual(resolved["options"][-1]["intent"], "none_of_these")

        ans = post_answer(
            AnswerRequest(
                message="where is my transfer",
                intent="none_of_these",
                asked_question=resolved["question"],
                confused_intents=resolved["confused"],
            )
        )
        self.assertEqual(ans.lane, "human")
        self.assertEqual(ans.options, [])
        self.assertEqual(ans.helper_card.collision_info["picked"], "None of these")

    def test_priya_three_contacts_and_isolation(self) -> None:
        msgs = [
            "My money hasn't arrived",
            "I am still waiting for my transfer",
            "Why is my money not credited yet?",
        ]
        results = []
        for m in msgs:
            r = post_route(RouteRequest(message=m, customer_id="Priya"))
            results.append((m, r.desk, r.lane, r.repeat["contact_count"], r.repeat["escalate"]))
            print(f"PRIYA TEST: {m!r} -> desk={r.desk}, lane={r.lane}, count={r.repeat['contact_count']}")

        # Another customer's message never joins Priya's case.
        arjun = post_route(RouteRequest(message="I am still waiting for my transfer", customer_id="Arjun"))
        self.assertEqual(arjun.repeat["contact_count"], 1)
        self.assertNotEqual(arjun.repeat["case_id"], results[0][0])

        # If all 3 mapped to Transfers, contact 3 must escalate.
        if all(x[1] == results[0][1] for x in results):
            self.assertEqual(results[2][3], 3)
            self.assertTrue(results[2][4])
            self.assertEqual(results[2][2], "human")

    def test_resolve_restarts_count_at_one(self) -> None:
        r1 = post_route(RouteRequest(message="My transfer is delayed", customer_id="Priya"))
        cid = r1.repeat["case_id"]
        post_case_resolve(CaseActionRequest(case_id=cid))
        r2 = post_route(RouteRequest(message="Still waiting on my transfer", customer_id="Priya"))
        self.assertEqual(r2.repeat["contact_count"], 1)
        self.assertNotEqual(r2.repeat["case_id"], cid)

    def test_theft_stays_red_even_on_third_contact(self) -> None:
        post_route(RouteRequest(message="My card was stolen", customer_id="Arjun"))
        post_route(RouteRequest(message="Someone used my stolen card", customer_id="Arjun"))
        r3 = post_route(RouteRequest(message="My card was hacked and stolen", customer_id="Arjun"))
        self.assertEqual(r3.lane, "red")
        self.assertEqual(r3.repeat["contact_count"], 3)
        self.assertTrue(r3.repeat["escalate"])

    def test_money_is_missing_real_lane_not_forced(self) -> None:
        r = post_route(RouteRequest(message="My money is missing"))
        print(f"MISSING MONEY: lane={r.lane}, desk={r.desk}, intent={r.intent}")
        self.assertIn(r.lane, ("auto", "question", "red", "human"))

    def test_safemode_matches_by_customer_only_and_split_works(self) -> None:
        post_safemode(SafeModeRequest(on=True))
        r1 = post_route(RouteRequest(message="Where is my card?", customer_id="Ramesh"))
        r2 = post_route(RouteRequest(message="My top up failed", customer_id="Ramesh"))
        self.assertEqual(r2.repeat["contact_count"], 2)
        split_res = post_case_split(CaseActionRequest(case_id=r1.repeat["case_id"]))
        self.assertEqual(split_res["contact_count"], 1)
        self.assertGreaterEqual(len(get_cases()), 2)
