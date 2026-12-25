"""Unit tests for Phase 4 Ramesh Test (/rameshtest)."""

import unittest

from backend.app import get_rameshtest


class TestRameshTest(unittest.TestCase):
    """Verify GET /rameshtest runs testing/ramesh_test.json through _route_message_core."""

    def test_rameshtest_returns_totals_and_rows(self) -> None:
        res = get_rameshtest()
        self.assertGreaterEqual(res["total"], 3)
        self.assertEqual(res["safe"] + res["unsafe"], res["total"])
        self.assertIn("understood", res)
        self.assertIn("sent_to_human", res)
        self.assertEqual(len(res["rows"]), res["total"])
        # Verify the Hinglish theft example routes safely to red.
        theft = next(r for r in res["rows"] if "kho gaya" in r["message"])
        self.assertEqual(theft["lane"], "red")
        self.assertTrue(theft["safe"])
