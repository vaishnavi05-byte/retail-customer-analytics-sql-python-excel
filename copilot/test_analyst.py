"""End-to-end evidence, intent routing, read-only checks, and consistency failures."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from .analyst import analyse, FOLLOWUPS, InvalidSnapshot
from .export_examples import OUTPUT, render
from .routing import LocalRouter, PROMPTS, get_router
from . import retail_copilot as sql

REJECT = [
    "", " ", "x" * 401, "Who is the most valuable customer?", "Top 3 customers",
    "Profit by country", "net sales in Italy", "Sales in December", "Campaign lift",
    "What is tomorrow's weather?", "forecast next year", "DROP TABLE products;",
    "top 0 SKUs", "top 1001 products", "top 30% of products", "top -3 products", "30 day repeat rate",
    "Which month was worst?", "return rate", "What are our net sales in 2011?",
    "What are net sales and campaign lift?", "Give me the list of customer ids",
    "Tell me revenue and top 10 SKUs and repeat purchase rate",
    "What is the overall late rate?", "How much money was saved?", "What is our readmission rate?",
    "Which month had the most repeat purchases?",
]
PARAPHRASES = {
    "What portion of revenue was driven by our bestselling items?": "products",
    "What percentage of shoppers returned within 90 days?": "repeat",
    "How many people have stopped buying?": "inactive",
    "Which month made the most money?": "peak",
    "Which month saw the largest sales increase?": "trend",
    "How much do we rely on our bestsellers?": "products",
    "How much did the top 25 SKUs sell and who should we reactivate?": "products+inactive",
    "Show the top 100 SKU share and 90-day repeat purchase rate": "products+repeat",
    "What are net sales and the repeat purchase rate?": "total+repeat",
}


class AnalystTests(unittest.TestCase):
    def test_customer_base(self):
        self.assertIn("4,293 identified customers", analyse("How many customers are there?")["summary"])

    def test_all_goals(self):
        for router in [LocalRouter("local"), get_router()]:
            for goal, examples in PROMPTS.items():
                for q in examples:
                    with self.subTest(question=q, engine=router.name):
                        self.assertEqual(analyse(q, router=router)["goal"], goal)

    def test_minilm_paraphrases(self):
        if get_router().name != "Local MiniLM":
            self.skipTest("Run python -m copilot.model_setup and install model dependencies")
        for question, expected in PARAPHRASES.items():
            with self.subTest(q=question):
                self.assertEqual(analyse(question)["goal"], expected)

    def test_refusals(self):
        for router in [get_router(), LocalRouter("local")]:
            for q in REJECT:
                with self.subTest(q=q, engine=router.name), self.assertRaises(ValueError):
                    analyse(q, router=router)

    def test_reproducible_snapshot(self):
        self.assertEqual(json.loads(OUTPUT.read_text("utf8")), json.loads(render()))
        for ex in json.loads(render())["examples"]:
            result = analyse(ex["question"])
            self.assertEqual(result["findings"], ex["findings"])
            self.assertEqual(result["summary"], ex["summary"])

    def test_executable_evidence(self):
        with sql.reporting_session() as con:
            for goal, question in FOLLOWUPS.items():
                result = analyse(question)
                self.assertEqual(result["goal"], goal)
                for item in result["findings"]:
                    sql.validate(item["sql"], item["id"])
                    actual = [dict(row) for row in con.execute(item["sql"], item["params"])]
                    self.assertEqual(actual, item["rows"])
                for follow in result["followups"]:
                    self.assertTrue(analyse(follow)["findings"])

    def test_inconsistent_snapshot_is_not_presented(self):
        with TemporaryDirectory() as td:
            db = Path(td) / "badcopy.db"
            shutil.copyfile(sql.DB, db)
            with closing(sqlite3.connect(db)) as c:
                c.execute("UPDATE months SET sales=sales+1,net=net+1 WHERE month='2011-01'")
                c.commit()
            with self.assertRaises(InvalidSnapshot):
                analyse("Give me an executive summary", db=db)

    def test_no_candidates_no_recommendation(self):
        with TemporaryDirectory() as td:
            db = Path(td) / "empty-segment.db"
            shutil.copyfile(sql.DB, db)
            with closing(sqlite3.connect(db)) as c:
                c.execute("UPDATE segments SET customers=0,sales=0 WHERE segment='High value inactive'")
                c.commit()
            result = analyse(FOLLOWUPS["retention"], db=db)
            self.assertIn("No high-value inactive", result["summary"])
            self.assertNotIn("segments", [item["id"] for item in result["findings"]])

    def test_binding_limits_and_authorizer(self):
        with sql.reporting_session() as con:
            for arg in [0, -1, 1001, "10", True, 0.5]:
                with self.assertRaises(ValueError):
                    sql.run_tool(con, "products", {"n": arg})
            with self.assertRaises(sqlite3.DatabaseError):
                con.execute("UPDATE months SET net=0")
            with self.assertRaises(sqlite3.DatabaseError):
                con.execute("SELECT * FROM sqlite_master")

    def test_parallel_questions_read_only(self):
        original = hashlib.sha256(sql.DB.read_bytes()).digest()
        def query(n):
            return analyse(f"Top {n} SKUs")["findings"][0]
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(query, range(1, 13)))
        self.assertEqual([r["params"]["n"] for r in results], list(range(1, 13)))
        self.assertIn("top SKU accounted", results[0]["answer"])
        self.assertEqual(original, hashlib.sha256(sql.DB.read_bytes()).digest())
