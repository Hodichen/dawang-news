import unittest
from unittest.mock import patch
import fetch_extra as fx

HEADER = "期間,合計-原始值,個人-原始值,民營企業-原始值\n"
def csv(rows):
    return (HEADER + rows).encode("utf-8-sig")

class Deposits(unittest.TestCase):
    def test_amounts_and_prior_period(self):
        raw = csv("2026M10,58549205,33166501,20004214\n2026M11,58198850,32158795,20713764\n")
        h = {}
        with patch.object(fx, "http_get", return_value=raw):
            cards = fx.deposit_cards(h)
        self.assertEqual(h["dep_total"][-1], ["2026-11", 58198850])
        self.assertEqual(cards[0]["value"], "58.20 兆元")
        self.assertIn("−0.60%", cards[0]["change"])
        self.assertEqual(cards[0]["prev_period"], "2026-10月底")

    def test_reject_invalid_totals_and_incomplete_latest(self):
        for rows in ["2026M11,100,100,100", "2026M11,100,,50", "2026M11,100,30,50\n2026M11,200,40,100"]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                fx.deposit_series(csv(rows))

    def test_reject_regressed_source(self):
        h = {"dep_total": [["2026-11", 58198850]]}
        with patch.object(fx, "http_get", return_value=csv("2026M10,58549205,33166501,20004214")):
            with self.assertRaises(ValueError):
                fx.deposit_cards(h)
        self.assertEqual(h["dep_total"][-1][0], "2026-11")

if __name__ == "__main__":
    unittest.main()
