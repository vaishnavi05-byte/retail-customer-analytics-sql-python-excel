import io
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import retail_copilot as rc
from brief import report


class RetailTests(unittest.TestCase):
    def test_public_examples(self):
        for metric, prompts in rc.PROMPTS.items():
            for question in prompts:
                with self.subTest(question=question):
                    self.assertEqual(rc.ask(question).metric, metric)

    def test_phrasings(self):
        for question, metric in [
            ("How many shoppers came back within 90 days?", "repeat"),
            ("Net revenue?", "total"),
            ("Which month earned the most revenue?", "peak"),
            ("What share did our top 30 SKUs generate?", "products"),
            ("Who should we reactivate?", "inactive"),
        ]:
            self.assertEqual(rc.ask(question).metric, metric)

    def test_top_skus(self):
        a = rc.ask("What share of sales do the top 100 products represent?")
        self.assertEqual(a.data, {"leading": 295058374, "total": 935094721})
        self.assertIn("31.55%", a.summary)
        self.assertLess(rc.ask("Top 10 SKUs").data["leading"], a.data["leading"])

    def test_repeat(self):
        a = rc.ask("What is our 90-day repeat rate?")
        self.assertEqual(a.data, {"repeat_count": 1496, "eligible": 3321})
        self.assertIn("45.05%", a.summary)

    def test_full_period(self):
        self.assertEqual(rc.ask("net revenue").data["net"], 935094721)
        self.assertEqual(rc.ask("inactive segment").data, {"customers": 108, "sales": 44257072})
        self.assertEqual(rc.ask("which month sold the most?").data["month"], "2011-11")

    def test_unsupported(self):
        for q in ("How much campaign lift?", "top 0 SKUs", "top 9999 products", "weather",
                  "30 day repeat rate", "profit by country", "net sales in France", "net sales in 2011",
                  "top 10 SKUs; SELECT 1", "bottom 20 products", "SELECT * FROM products"):
            with self.subTest(question=q), self.assertRaises(ValueError):
                rc.ask(q)

    def test_ast_contract(self):
        for sql in ("SELECT 1", "DELETE FROM products", "SELECT * FROM products",
                    "SELECT * FROM customer_list", "PRAGMA user_version",
                    rc.QUERIES["total"] + "; SELECT 2", rc.QUERIES["total"] + " WHERE net>0"):
            with self.subTest(sql=sql), self.assertRaises(ValueError):
                rc.validate(sql, "total")

    def test_readonly_authorizer(self):
        self.assertEqual(rc.authorize(sqlite3.SQLITE_UPDATE, "months", "net", "main", None), sqlite3.SQLITE_DENY)
        self.assertEqual(rc.authorize(sqlite3.SQLITE_READ, "customers", "id", "main", None), sqlite3.SQLITE_DENY)
        with tempfile.TemporaryDirectory() as td:
            missing = Path(td) / "absent.db"
            with self.assertRaises(sqlite3.OperationalError):
                rc.ask("net sales", db=missing)
            self.assertFalse(missing.exists())

    def test_mocked_gemini(self):
        def reply(text):
            return io.BytesIO(json.dumps({"candidates":[{"content":{"parts":[{"text":text}]}}]}).encode())
        with patch.dict(rc.os.environ, {"GEMINI_API_KEY": "test-only"}):
            with patch.object(rc, "urlopen", return_value=reply('"products"')) as api:
                a = rc.ask("Top 25 SKUs", model="gemini-test")
                self.assertEqual(a.params, {"n": 25})
                request = api.call_args.args[0]
                self.assertNotIn("test-only", request.full_url)
                self.assertNotIn(b"935094721", request.data)
                self.assertNotIn(b"SELECT", request.data)
            with patch.object(rc, "urlopen", return_value=reply('"SELECT * FROM products"')):
                with self.assertRaises(ValueError):
                    rc.ask("Top 25 SKUs", model="gemini-test")

    def test_report(self):
        with tempfile.TemporaryDirectory() as td:
            html = report([rc.ask(ex[0]) for ex in rc.PROMPTS.values()],
                          Path(td) / "brief.html").read_text(encoding="utf-8")
            self.assertIn("31.55%", html)
            self.assertIn("45.05%", html)
            self.assertEqual(html.count("<details>"), 5)


if __name__ == "__main__":
    unittest.main()
