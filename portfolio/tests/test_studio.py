"""Exercise the project boundaries, evidence contract and actual routing stack."""
from concurrent.futures import ThreadPoolExecutor
import json
import logging
import sys
from pathlib import Path
import unittest

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analysis import PROJECTS, module, routing, run, scope
from studio import app

logging.getLogger('httpx').setLevel(logging.WARNING)


class Studio(unittest.TestCase):
    def test_every_example_and_followup(self):
        for k in PROJECTS:
            questions=scope(k)["examples"]
            if k!="retail":
                questions=[q for examples in module(k).PROMPTS.values() for q in examples]
            followups=set()
            for q in questions:
                with self.subTest(k=k,q=q):
                    r=run(k,q)
                    json.dumps(r,allow_nan=False)
                    self.assertTrue(r["summary"] and r["findings"])
                    self.assertTrue(all({"title","answer","note","rows"} <= f.keys() for f in r["findings"]))
                    followups.update(r["followups"])
            for q in followups:
                with self.subTest(followup=q):
                    self.assertTrue(run(k,q)["summary"])

    def test_api_read_only(self):
        with TestClient(app,base_url="http://127.0.0.1:8787") as c:
            for k in PROJECTS:
                path="/api/projects/"+k
                self.assertIn("portfolio-navigation",c.get(f"/{k}/").text)
                scope_info=c.get(path).json()
                case=c.post(path,json={"question":scope_info["examples"][0]}).json()
                self.assertTrue(case["summary"])
                for bad in [{"question":" "},{"question":"x"*401},{"question":"SELECT * FROM products"},
                            {"question":"what is the weather?"},{"sql":"DELETE FROM row"}]:
                    self.assertEqual(c.post(path,json=bad).status_code,422)
            for path in ["/data/pharma.json","/analysis.py","/retail/copilot/retail.db","/api/projects/unknown"]:
                self.assertEqual(c.get(path).status_code,404)
            self.assertEqual(c.get("/",headers={"host":"unknown.invalid"}).status_code,400)

    def test_reject_wrong_scope(self):
        for k,q in [
            ("retail","What is the overall late rate?"),
            ("pharma","What is our customer repeat purchase rate?"),
            ("delivery","What is the average readmission rate?"),
            ("hospital","What percentage of medications got more expensive?"),
            ("hospital","What is the late delivery rate for RJ?"),
            ("pharma","How many orders were delayed?"),
            ("pharma","What were the biggest price jumps in California?"),
        ]:
            with self.subTest(q=q), self.assertRaises(ValueError):
                run(k,q)

    def test_semantic_regressions(self):
        if routing.get_router().name!="Local MiniLM":
            self.skipTest("Optional local MiniLM not installed")
        items = [
            ("hospital","What's the overall readmission rate?","8.97%"),
            ("hospital","How many unique patients are there?","71,518"),
            ("hospital","What percent of patients aged 50-59 came back?","7.12%"),
            ("hospital","Compare review thresholds of 1+ and 3+ prior visits","9.1"),
            ("delivery","Compare RJ and SP","4.49%"),
            ("delivery","What is the overall late rate?","6.77%"),
            ("retail","How many customers are there?","4,293"),
            ("retail","How much did the top 75 products contribute?","26.43%"),
            ("pharma","What percentage of costs was covered with 10 slots?","30.48%"),
            ("pharma","How many alerts did we have in December 2025?","253"),
            ("pharma","Compare 5 vs 10 vs 20 reviews","39.71%"),
        ]
        def answer(item):
            return run(*item[:2])["summary"]
        with ThreadPoolExecutor(max_workers=4) as pool:
            for case, result in zip(items,pool.map(answer,items)):
                with self.subTest(q=case[1]):
                    self.assertIn(case[2],result)
