"""A bounded natural-language-to-SQL assistant for the retail dashboard."""
import argparse
from collections import Counter
from contextlib import closing, contextmanager
from functools import lru_cache
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import re
import sqlite3
from urllib.request import Request, urlopen

import sqlglot
from sqlglot import exp

HERE = Path(__file__).resolve().parent
DB = HERE / "retail.db"
PROMPTS = {
    "products": [
        "What share of net sales came from the top 100 SKUs?",
        "How concentrated is revenue across our best selling products?",
        "Show product Pareto concentration for the top items",
        "What percentage of net revenue did the leading products contribute?",
    ],
    "repeat": [
        "What was the 90-day repeat purchase rate?",
        "How many customers bought again within 90 days?",
        "Which share of eligible shoppers made a second purchase?",
        "Show customer retention and repeat buyers",
    ],
    "inactive": [
        "How many high value customers were inactive?",
        "How much did lapsed customers spend before going inactive?", "Inactive segment",
        "Who should we target for a reactivation test?",
        "Show dormant high spenders and their historical purchases",
    ],
    "total": [
        "What were total net sales after credits?", "Net sales", "Net revenue",
        "How much revenue did the store generate?",
        "What was the value of credit notes?",
        "Give me overall sales and credits", "How much did we sell?",
    ],
    "peak": [
        "Which month had the highest net sales?",
        "What was our best month for revenue?", "Which month sold the most?",
        "When did monthly sales peak?",
    ],
}
QUERIES = {
    "products": """SELECT SUM(net) AS leading, (SELECT SUM(net) FROM products) AS total
        FROM (SELECT net FROM products ORDER BY net DESC, sku LIMIT :n) AS leaders""",
    "repeat": """SELECT SUM(repeat_customers) AS repeat_count, SUM(eligible_customers) AS eligible
        FROM repeat_cohorts""",
    "inactive": """SELECT customers, sales FROM segments WHERE segment = 'High value inactive'""",
    "total": """SELECT SUM(sales) AS sales, SUM(credits) AS credits, SUM(net) AS net FROM months""",
    "peak": """SELECT month, net FROM months ORDER BY net DESC, month LIMIT 1""",
    "trend": """SELECT month, sales, credits, net FROM months ORDER BY month""",
    "segments": """SELECT segment, customers, sales FROM segments ORDER BY sales DESC, segment""",
    "cohorts": """SELECT first_purchase_month, eligible_customers, repeat_customers
        FROM repeat_cohorts ORDER BY first_purchase_month""",
}
TABLES = {"products", "repeat_cohorts", "segments", "months"}
UNSUPPORTED = "Choose net sales, peak month, top N SKUs, 90-day repeat purchases or inactive customers."


def terms(text):
    words = re.findall(r"[a-z]+", text.lower().replace("stock keeping units", "skus"))
    stop = set("a an of who the for to or at was were which what our me i how did is in from and with show".split())
    return {w.rstrip("s") for w in words if w not in stop}


EXAMPLES = [(metric, terms(q)) for metric, examples in PROMPTS.items() for q in examples]
DF = Counter(w for _, words in EXAMPLES for w in words)


def classify(question):
    """Nearest example by cosine similarity with inverse document frequency weights."""
    tokens = terms(question)
    def weight(word):
        return (1 + math.log((1 + len(EXAMPLES)) / (1 + DF[word]))) ** 2
    def mass(words):
        return sum(weight(s) for s in sorted(words))
    def score(example):
        return mass(tokens & example) / math.sqrt(max(1, mass(tokens) * mass(example)))
    if tokens & {"sku", "product", "item", "pareto", "concentration", "concentrated"} and not (
        tokens & {"repeat", "month", "inactive", "monthly"}):
        return "products"
    scores = {key: max(score(w) for k, w in EXAMPLES if k == key) for key in PROMPTS}
    best, second = sorted(scores, key=scores.get, reverse=True)[:2]
    if scores[best] < .29 or scores[best] - scores[second] < .045:
        raise ValueError(UNSUPPORTED)
    return best


def gemini_metric(question, model):
    """Optional Gemini classifier. Only a metric ID comes back, never SQL or values."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key or not re.fullmatch(r"[a-zA-Z0-9._-]+", model):
        raise ValueError("Provide GEMINI_API_KEY and a valid Gemini model ID for --gemini.")
    schema = {"type": "string", "enum": list(PROMPTS) + ["unsupported"]}
    instruction = ("Select a retail metric for this question. Only full-period totals are supported. "
                   "Choose unsupported for unrelated questions, multiple metrics, or unavailable filters. "
                   "Examples: " + json.dumps(PROMPTS))
    payload = {"systemInstruction": {"parts": [{"text": instruction}]},
               "contents": [{"role": "user", "parts": [{"text": question}]}],
               "generationConfig": {"responseMimeType": "application/json", "responseJsonSchema": schema}}
    req = Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                  data=json.dumps(payload).encode(), headers={"Content-Type": "application/json",
                                                             "x-goog-api-key": key})
    with urlopen(req, timeout=20) as reply:
        answer = json.load(reply)
    try:
        metric = json.loads(answer["candidates"][0]["content"]["parts"][0]["text"])
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise ValueError("Gemini did not return a metric.") from exc
    if not isinstance(metric, str) or metric not in PROMPTS:
        raise ValueError(UNSUPPORTED)
    return metric


def plan(question, model=None):
    if not question.strip() or len(question) > 400 or re.search(
        r"[;=]|--|/\*|\b(select|delete|alter|update|insert|drop|attach|pragma|campaign|redemption|"
        r"lift|profit|forecast|predict|margin|country|region|excluding|except|gross|last year|by country|redemptions|yesterday|average|weekly|quarter|per day|maximum|minimum|growth)\b", question, re.I
    ):
        raise ValueError(UNSUPPORTED)
    if re.search(r"\b(?:in|for|from|of)\s+(?:france|germany|usa|uk|spain|australia|japan|canada)\b", question, re.I):
        raise ValueError(UNSUPPORTED)
    if re.search(r"\b(?:in|for|from)\s+(?!the\b|a\b|all\b|our\b|top\b|net\b|sales\b|revenue\b|reactivation\b|credits\b|at\b|over\b|high\b|[0-9])\w+", question, re.I):
        raise ValueError(UNSUPPORTED)
    metric = gemini_metric(question, model) if model else classify(question)
    if metric == "products" and re.search(r"\b(bottom|least|lowest|list|names|which products)\b", question, re.I):
        raise ValueError(UNSUPPORTED)
    numbers = re.findall(r"\d+", question)
    if metric == "products":
        m = re.search(r"\btop\s+([0-9]{1,4})\b", question, re.I)
        if numbers and (not m or numbers != [m[1]] or not 1 <= int(m[1]) <= 1000):
            raise ValueError("Use top N with N between 1 and 1000.")
        return metric, {"n": int(m[1]) if m else 100}
    if numbers and (metric not in ("inactive", "repeat") or numbers != ["90"]):
        raise ValueError(UNSUPPORTED)
    return metric, {}


def validate(sql, metric):
    """Require exact agreement with an approved SELECT tree, including its table and LIMIT."""
    try:
        trees = sqlglot.parse(sql, read="sqlite")
    except sqlglot.errors.SqlglotError as exc:
        raise ValueError("SQL rejected.") from exc
    if metric not in QUERIES or len(trees) != 1 or not isinstance(trees[0], exp.Select):
        raise ValueError("Only one approved SELECT is allowed.")
    tree = trees[0]
    if any(t.name not in TABLES for t in tree.find_all(exp.Table)):
        raise ValueError("Table outside the reporting snapshot.")
    if tree != sqlglot.parse_one(QUERIES[metric], read="sqlite"):
        raise ValueError("Query does not match the approved metric.")
    return tree.sql(dialect="sqlite")


def authorize(action, arg1, arg2, db, origin):
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and db == "main" and arg1 in TABLES:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() == "sum":
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


@lru_cache(maxsize=16)
def _validated_template(metric, template):
    # Only program-owned templates are cached. A changed template gets a new key.
    return validate(template, metric)


@contextmanager
def reporting_session(db=DB):
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as con:
        con.execute("PRAGMA query_only = ON")
        con.execute("PRAGMA trusted_schema = OFF")
        con.execute("BEGIN")
        con.row_factory = sqlite3.Row
        con.set_authorizer(authorize)
        yield con


def run_tool(con, metric, params):
    if metric not in QUERIES:
        raise ValueError("Unknown metric.")
    if metric == "products":
        if set(params) != {"n"} or type(params["n"]) is not int or not 1 <= params["n"] <= 1000:
            raise ValueError("Use an integer SKU count from 1 to 1000.")
    elif params:
        raise ValueError("Unexpected parameters.")
    sql = _validated_template(metric, QUERIES[metric])
    rows = [dict(r) for r in con.execute(sql, params).fetchmany(13)]
    if not rows or len(rows) > 12 or any(None in row.values() for row in rows):
        raise ValueError("Invalid reporting snapshot.")
    return rows, sql


def read_metric(metric, params, db=DB):
    with reporting_session(db) as con:
        rows, sql = run_tool(con, metric, params)
        return rows[0], sql


def money(pence):
    return f"£{pence / 100:,.2f}"


def describe(k, r, params):
    if k == "products":
        subject = "The top SKU" if params["n"] == 1 else f"The top {params['n']} SKUs"
        return (f"{subject} accounted for {r['leading']/r['total']:.2%} of net sales "
                f"({money(r['leading'])} of {money(r['total'])}).")
    if k == "repeat":
        return (f"{r['repeat_count']:,} of {r['eligible']:,} eligible customers "
                f"({r['repeat_count']/r['eligible']:.2%}) bought again within 90 days.")
    if k == "inactive":
        return (f"{r['customers']} high-value customers had no purchase for at least 90 days. "
                f"Their prior purchases totaled {money(r['sales'])}.")
    if k == "peak":
        return f"Net sales peaked in {r['month']} at {money(r['net'])}."
    return f"Net sales were {money(r['net'])} after {money(r['credits'])} in credits."


@dataclass
class Answer:
    metric: str
    params: dict
    data: dict
    sql: str
    summary: str


def ask(question, model=None, db=DB):
    k, params = plan(question, model)
    row, sql = read_metric(k, params, db)
    return Answer(k, params, row, sql, describe(k, row, params))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("question", nargs="?")
    p.add_argument("--gemini", metavar="MODEL", help="Send the question and metric examples to Gemini.")
    p.add_argument("--report", action="store_true", help="Write the HTML executive report locally.")
    args = p.parse_args()
    try:
        if args.report:
            from brief import report
            print(report([ask(examples[0], args.gemini) for examples in PROMPTS.values()]))
        elif args.question:
            result = ask(args.question, args.gemini)
            print("UCI Online Retail | Dec 2010 to Nov 2011 | All markets")
            print(result.summary, result.sql, result.params, sep="\n")
        else:
            p.print_help()
    except (OSError, ValueError, sqlite3.DatabaseError) as error:
        p.error(str(error))
