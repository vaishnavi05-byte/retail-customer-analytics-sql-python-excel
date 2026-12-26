"""Offline checks against the original pipeline exports and optional line-level data."""
from collections import Counter
from contextlib import closing
import csv
import json
from pathlib import Path
import sqlite3
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
SOURCE = DATA / "retail.sqlite"
sys.path.insert(0, str(ROOT))
from copilot.analyst import analyse
from copilot.routing import LocalRouter


def records(filename):
    with (DATA / filename).open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


class AgentDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.router = LocalRouter(mode="local")
        cls.metrics = json.loads((ROOT / "reports" / "metrics.json").read_text(encoding="utf-8"))

    def ask(self, question, goal):
        result = analyse(question, router=self.router)
        self.assertEqual(result["goal"], goal)
        return result["summary"], {f["id"]: f["rows"] for f in result["findings"]}

    def test_overview(self):
        summary, evidence = self.ask("Give me an executive summary", "brief")
        m = self.metrics
        self.assertEqual(evidence["total"], [{
            "sales": m["gross_sales_pence"], "credits": m["credit_value_pence"],
            "net": m["net_sales_pence"],
        }])
        self.assertEqual(evidence["repeat"], [{
            "eligible": m["repeat_90d_eligible"], "repeat_count": m["repeat_90d_customers"],
        }])
        self.assertEqual(evidence["inactive"][0]["customers"], m["high_value_inactive_customers"])
        self.assertEqual(evidence["products"][0]["total"], m["net_sales_pence"])
        self.assertIn(f"£{m['net_sales_pence'] / 100:,.2f}", summary)
        self.assertIn(f"{m['repeat_90d_rate']:.2%}", summary)

    def test_monthly_movements_and_peak(self):
        months = [dict(month=r["month"], sales=int(r["sales_pence"]),
                       credits=int(r["credit_pence"]), net=int(r["net_pence"]))
                  for r in records("monthly_growth.csv")]
        summary, evidence = self.ask("Show monthly sales trends", "trend")
        self.assertEqual(evidence["trend"], months)
        peak = max(months, key=lambda r: r["net"])
        self.assertEqual(evidence["peak"], [dict(month=peak["month"], net=peak["net"])])
        increase, prior = max((b["net"] - a["net"], a["net"]) for a, b in zip(months, months[1:]))
        self.assertIn(f"£{increase / 100:,.2f}", summary)
        self.assertIn(f"{increase / prior:.2%}", summary)

    def test_cohorts_include_small_groups_in_weighted_rate(self):
        expected = [dict(first_purchase_month=r["first_purchase_month"],
                         eligible_customers=int(r["eligible_customers"]),
                         repeat_customers=int(r["repeat_customers"]))
                    for r in records("repeat_90_days.csv")]
        summary, evidence = self.ask("Compare repeat purchase rates by cohort", "cohorts")
        self.assertEqual(evidence["cohorts"], expected)
        self.assertEqual(evidence["repeat"], [{
            "eligible": sum(r["eligible_customers"] for r in expected),
            "repeat_count": sum(r["repeat_customers"] for r in expected),
        }])
        best = max(r["repeat_customers"] / r["eligible_customers"] for r in expected
                   if r["eligible_customers"] >= 50)
        self.assertIn(f"{best:.2%}", summary)

    def test_rfm_and_retention(self):
        customers = records("customer_rfm.csv")
        counts, spend = Counter(), Counter()
        for row in customers:
            counts[row["segment"]] += 1
            spend[row["segment"]] += int(row["monetary_pence"])
        expected = [dict(segment=s, customers=counts[s], sales=amount)
                    for s, amount in spend.most_common()]
        summary, evidence = self.ask("Show the RFM segments", "segments")
        self.assertEqual(evidence["segments"], expected)
        self.assertIn(f"{expected[0]['sales'] / sum(spend.values()):.2%}", summary)

        summary, evidence = self.ask("Where should we focus customer retention efforts?", "retention")
        self.assertEqual(evidence["segments"], expected)
        self.assertEqual(evidence["repeat"][0]["repeat_count"], self.metrics["repeat_90d_customers"])
        target = "High value inactive"
        self.assertEqual(evidence["inactive"], [dict(customers=counts[target], sales=spend[target])])
        self.assertIn(f"{counts[target] / len(customers):.2%}", summary)

    def test_inactive_spend_is_historical_positive_sales(self):
        summary, evidence = self.ask("How many high value customers are inactive?", "inactive")
        amount = self.metrics["high_value_inactive_historical_sales_pence"]
        count = self.metrics["high_value_inactive_customers"]
        self.assertEqual(evidence["inactive"], [dict(customers=count, sales=amount)])
        self.assertIn(f"£{amount / 100:,.2f}", summary)

    @unittest.skipUnless(SOURCE.is_file(), "Run scripts/pipeline.py for line-level checks")
    def test_top_n_from_all_merchandise_lines(self):
        # The published product credit ranking excludes some SKUs. Use signed
        # source amounts, including anonymous sales, for the complete denominator.
        with closing(sqlite3.connect(SOURCE.as_uri() + "?mode=ro", uri=True)) as db:
            rows = db.execute("""
                SELECT SUM(amount_pence) FROM classified_lines
                WHERE classification IN ('sale', 'credit')
                  AND invoice_date >= ? AND invoice_date < ?
                GROUP BY stock_code
            """, (self.metrics["report_start"], self.metrics["report_end_exclusive"]))
            ranked = sorted((row[0] for row in rows), reverse=True)
        total = sum(ranked)
        self.assertEqual(total, self.metrics["net_sales_pence"])
        brief, evidence = self.ask("Give me an executive summary", "brief")
        self.assertEqual(evidence["products"][0]["leading"], sum(ranked[:100]))
        self.assertIn(f"{sum(ranked[:100]) / total:.2%}", brief)
        for n in (1, 7, 37, 100, 351, 1000):
            with self.subTest(n=n):
                summary, evidence = self.ask(f"What share of net sales came from the top {n} SKUs?",
                                             "products")
                expected = sum(ranked[:n])
                self.assertEqual(evidence["products"], [dict(leading=expected, total=total)])
                self.assertIn(f"{expected / total:.2%}", summary)


if __name__ == "__main__":
    unittest.main()
