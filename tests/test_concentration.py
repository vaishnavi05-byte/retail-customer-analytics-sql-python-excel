"""Verify all selectable points and marginal comparisons against independent ranking."""
from contextlib import closing
from itertools import accumulate
import json
from pathlib import Path
import sqlite3
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ProductConcentrationTests(unittest.TestCase):
    def test_published_curve(self):
        payload = json.loads((ROOT / "web" / "concentration.json").read_text(encoding="utf-8"))
        self.assertEqual(set(payload), {"skuCount", "netPence", "cumulativePence"})
        uri = (ROOT / "copilot" / "retail.db").as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as database:
            net = sorted((sales - credits for sales, credits in database.execute(
                "SELECT sales, credits FROM products")), reverse=True)
        self.assertEqual(payload["netPence"], sum(net))
        self.assertEqual(payload["skuCount"], len(net))
        curve = payload["cumulativePence"]
        self.assertEqual(curve, list(accumulate(net[:1050], initial=0)))
        self.assertEqual(curve[100], 295058374)
        self.assertEqual(payload["netPence"], 935094721)
        for rank in range(1, 1001):
            self.assertEqual(curve[rank+50] - curve[rank], sum(net[rank:rank+50]))


if __name__ == "__main__":
    unittest.main()
