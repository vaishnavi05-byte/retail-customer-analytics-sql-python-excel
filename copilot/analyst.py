"""Bounded analysis agent. Route a question, gather evidence, cross-check it, explain it."""
from __future__ import annotations

import re

from . import retail_copilot as sql
from .routing import EXAMPLES, get_router, validate_question

PERIOD = "Dec 2010 – Nov 2011 · All markets"

TITLES = {
    "products": "Product concentration", "repeat": "Repeat purchases",
    "inactive": "Reactivation candidates", "total": "Net merchandise sales",
    "peak": "Peak sales month", "trend": "Monthly sales movements",
    "segments": "Customer segments", "cohorts": "Repeat purchases by cohort",
}
NOTES = {
    "products": "Ranked by sales less credits, breaking ties by stock code.",
    "repeat": "Only customers with 90 days of follow-up qualify. A same-day invoice is not a repeat.",
    "inactive": "Top spending quartile as of 1 December 2011. Prior spend is historical, not predicted revenue.",
    "total": "Sales less credit notes issued in the period, including purchases without customer IDs. Before costs.",
    "peak": "Only complete months are included. December 2011 is incomplete.",
    "trend": "Largest month-on-month increase in net sales, measured in pounds. The series is not seasonally adjusted.",
    "segments": "Mutually exclusive RFM groups. Monetary value uses positive sales for identified customers only.",
    "cohorts": "Ranked cohorts require at least 50 eligible shoppers. All cohorts count in the overall weighted rate.",
}
FOLLOWUPS = {
    "products": "How concentrated are sales among the top 50 SKUs?",
    "repeat": EXAMPLES[3], "inactive": EXAMPLES[2], "total": EXAMPLES[5],
    "peak": EXAMPLES[4], "trend": "Show monthly sales trends",
    "segments": "Show the RFM segments", "cohorts": "Compare repeat purchase rates by cohort",
    "retention": "Where should we focus customer retention efforts?",
    "brief": EXAMPLES[0],
}


class InvalidSnapshot(RuntimeError):
    """Do not report results when the underlying evidence disagrees."""


def check(condition):
    if not condition:
        raise InvalidSnapshot("The reporting data failed a consistency check.")


def describe(tool, rows, params):
    first = rows[0]
    if tool == "trend":
        check(len(rows) == 12 and len({r["month"] for r in rows}) == 12)
        check(all(r["net"] == r["sales"] - r["credits"] for r in rows))
        prior, current = max(zip(rows, rows[1:]), key=lambda pair: pair[1]["net"] - pair[0]["net"])
        change = current["net"] - prior["net"]
        check(prior["net"] > 0 and change > 0)
        def movement(key):
            delta = current[key] - prior[key]
            if delta == 0:
                return "were unchanged"
            return ("rose by " if delta > 0 else "fell by ") + sql.money(abs(delta))
        return (f"The largest monthly increase was {sql.money(change)} ({change / prior['net']:.2%}), "
                f"from {prior['month']} to {current['month']}. "
                f"Positive sales {movement('sales')} and credits {movement('credits')}.")
    if tool == "cohorts":
        ranked = [r for r in rows if r["eligible_customers"] >= 50]
        check(ranked and all(0 <= r["repeat_customers"] <= r["eligible_customers"] for r in rows))
        def rate(row):
            return row["repeat_customers"] / row["eligible_customers"]
        best = max(ranked, key=rate)
        return (f"The {best['first_purchase_month']} cohort had the highest 90-day repeat rate "
                f"among cohorts with at least 50 eligible customers. "
                f"{best['repeat_customers']:,} of {best['eligible_customers']:,} returned ({rate(best):.2%}).")
    if tool == "segments":
        total = sum(r["sales"] for r in rows)
        check(total > 0)
        return (f"There were {sum(r['customers'] for r in rows):,} identified customers. "
                f"{first['segment']} accounted for {first['sales'] / total:.2%} of positive sales "
                f"from identified customers ({sql.money(first['sales'])} from {first['customers']:,} customers).")
    check(len(rows) == 1)
    if tool == "total":
        check(first["net"] == first["sales"] - first["credits"] and first["sales"] > 0)
    elif tool == "repeat":
        check(first["eligible"] > 0 and 0 <= first["repeat_count"] <= first["eligible"])
    elif tool == "products":
        check(first["total"] > 0)
    return sql.describe(tool, first, params)


class Investigation:
    """One read transaction per question. Tools have no access to arbitrary SQL."""
    def __init__(self, con):
        self.con = con
        self.findings = {}

    def gather(self, tool, **params):
        if tool in self.findings:
            check(self.findings[tool]["params"] == params)
            return self.findings[tool]["rows"]
        rows, statement = sql.run_tool(self.con, tool, params)
        self.findings[tool] = {
            "id": tool, "title": TITLES[tool], "answer": describe(tool, rows, params),
            "sql": statement, "params": params, "rows": rows,
            "note": NOTES[tool] + (" Monetary columns are in pence." if tool not in {"repeat", "cohorts"} else ""),
        }
        return rows

    def sales(self, n):
        total = self.gather("total")[0]
        top = self.gather("products", n=n)[0]
        check(top["total"] == total["net"])
        return total, top

    def retention(self):
        repeat = self.gather("repeat")[0]
        inactive = self.gather("inactive")[0]
        # Only suggest a test when a genuine historical segment exists.
        if inactive["customers"] > 0:
            groups = self.gather("segments")
            target = next((g for g in groups if g["segment"] == "High value inactive"), None)
            check(target and all(target[key] == inactive[key] for key in ("customers", "sales")))
            count = sum(g["customers"] for g in groups)
            return (f"Test a win-back offer with a holdout group. {inactive['customers']:,} high-value "
                    f"customers went inactive ({inactive['customers'] / count:.2%} of identified shoppers). "
                    f"They previously spent {sql.money(inactive['sales'])}. No campaign lift has been measured.")
        return f"No high-value inactive shoppers met the rule. {repeat['repeat_count']:,} customers returned within 90 days."

    def investigate(self, goal, params):
        if goal == "brief":
            total, products = self.sales(100)
            repeat = self.gather("repeat")[0]
            inactive = self.gather("inactive")[0]
            self.gather("peak")
            return (f"Net sales reached {sql.money(total['net'])}. The top 100 SKUs generated "
                    f"{products['leading']/products['total']:.2%} of net sales. "
                    f"{repeat['repeat_count']/repeat['eligible']:.2%} of eligible shoppers returned within 90 days. "
                    f"{inactive['customers']:,} high-value customers qualified for a win-back test.")
        if goal == "retention":
            return self.retention()
        if goal == "products":
            self.sales(params["n"])
        else:
            rows = self.gather(goal, **params)
            if goal == "cohorts":
                repeat = self.gather("repeat")[0]
                check(sum(c["eligible_customers"] for c in rows) == repeat["eligible"] and
                      sum(c["repeat_customers"] for c in rows) == repeat["repeat_count"])
            elif goal == "trend":
                total = self.gather("total")[0]
                check(all(sum(r[k] for r in rows) == total[k] for k in ("sales", "credits", "net")))
                peak = self.gather("peak")[0]
                check(max(rows, key=lambda r: r["net"])["month"] == peak["month"])
        return self.findings[goal]["answer"]


def plan(question, router):
    """Plan one goal or two distinct, independently supported questions."""
    validate_question(question)
    parts = re.split(r"\s+(?:and|plus|as well as)\s+|\?\s+(?=\w)", question.strip(), flags=re.I)
    if len(parts) > 2:
        raise ValueError("Ask about at most two measures at a time.")
    if len(parts) == 2 and not re.search(
        r"sales and credits|retention and repeat|repeat purchase and reactivation|sales and credit notes|"
        r"spenders and their historical purchases",
        question, re.I
    ):
        pair = [router.route(q) for q in parts]
        if pair[0][0] == pair[1][0] or "brief" in (p[0] for p in pair):
            raise ValueError("Choose two distinct measures or ask for an executive summary.")
        return pair
    return [router.route(question)]


def analyse(question: str, *, db=sql.DB, router=None):
    router = router or get_router()
    tasks = plan(question, router)
    goal = tasks[0][0]
    with sql.reporting_session(db) as con:
        case = Investigation(con)
        summary = " ".join(case.investigate(name, params) for name, params in tasks)
    priority = {
        "brief": ["retention", "trend", "cohorts"],
        "products": ["trend", "repeat"], "peak": ["trend", "products"],
        "repeat": ["cohorts", "retention"], "inactive": ["retention", "segments"],
        "retention": ["cohorts", "products"], "cohorts": ["retention", "segments"],
        "segments": ["retention", "cohorts"], "total": ["trend", "products"],
        "trend": ["products", "repeat"],
    }
    # Show the user's requested metric before its reconciliation evidence.
    goals = [name for name, _ in tasks]
    order = sorted(case.findings, key=lambda k: goals.index(k) if k in goals else len(goals))
    return {"question": question.strip(), "engine": router.name, "period": PERIOD, "goal": "+".join(goals),
            "summary": summary, "findings": [case.findings[k] for k in order],
            "followups": [FOLLOWUPS[k] for k in priority[goal] if k not in goals]}
