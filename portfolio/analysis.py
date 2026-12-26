"""Local project routing. Each agent can use only its own aggregate evidence."""
from dataclasses import dataclass
from functools import lru_cache
import importlib
from pathlib import Path
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parent
CV = ROOT.parent.parent
RETAIL = ROOT.parent
sys.path.insert(0, str(RETAIL))

import os
os.environ.setdefault("RETAIL_MODEL_DIR", str(ROOT / "model"))
from copilot import analyst, routing

@dataclass(frozen=True)
class Project:
    title: str
    source: str
    scope: str
    web: Path


PROJECTS = {
    "retail": Project("Retail", "UCI Online Retail", "Dec 2010 – Nov 2011 · All markets", RETAIL / "web"),
    "pharma": Project("Procurement", "CMS Medicaid drug data", "Historical price alerts · Modelled costs", RETAIL / "web/pharma"),
    "hospital": Project("Readmissions", "UCI Diabetes 130-US Hospitals", "1999–2008 · 69,973 patients · Historical comparisons", RETAIL / "web/hospital"),
    "delivery": Project("Delivery", "Olist Brazilian e-commerce", "Sep 2016 – Aug 2018 · Delivered orders", CV / "ecommerce-sales-analysis/web" if (CV / "ecommerce-sales-analysis/web").is_dir() else CV / "olist-studio/web"),
}
REJECT = re.compile(r"[;=@<>]|--|/\*|\b(?:drop|insert|update|delete|pragma|select|password|"
                    r"emails?|phone|patient ids?|names?|individual|personal|forecast\w*|predict\w*|"
                    r"current price|tomorrow|ignore|weather|recipe|joke|secrets?|system prompt)\b", re.I)


def normal(text):
    text = unicodedata.normalize("NFKD", text.casefold())
    return " ".join(re.findall(r"[a-z0-9]+", text))


OTHER_TOPICS = {
    "pharma": r"late|on time|deliveries|delivery|revenue|customers?|repeat purchases?|readmissions?|patients?|hospital|shipping|orders?|delayed|california|new york|texas|by state",
    "hospital": r"late|deliveries|shipping|delivery|revenue|customers?|repeat purchases?|retail|price jumps?|sales|procurement",
    "delivery": r"readmissions?|patients?|hospital|repeat purchases?|rfm|medicaid|prescriptions?|drug prices?|sku|procurement",
}
OVERVIEW = re.compile(r"(?:(?:give me|show me|create|generate|write) )?(?:a |an |the )?"
                      r"(?:executive |project |business )?(?:summary|brief|overview|key insights|key findings|key takeaways)"
                      r"|what are the (?:key|main|most important) (?:findings|insights|takeaways|results)")


def module(key):
    if key not in PROJECTS or key == "retail":
        raise ValueError("Choose a project.")
    return importlib.import_module(key + "_analysis")


def scope(key):
    if key not in PROJECTS:
        raise ValueError("Choose a project.")
    p = PROJECTS[key]
    examples = list(analyst.EXAMPLES) + [analyst.FOLLOWUPS[k] for k in ("cohorts","segments","trend","retention")] if key == "retail" else [
        items[0] for items in module(key).PROMPTS.values()
    ]
    return {"key": key, "title": p.title, "source": p.source, "scope": p.scope,
            "engine": routing.get_router().name, "examples": examples}


@lru_cache(maxsize=3)
def index(key):
    pairs = [(label, q) for label, items in module(key).PROMPTS.items() for q in items]
    router = routing.get_router()
    vectors = router._embed([q for _, q in pairs]) if router.name == "Local MiniLM" else None
    return pairs, vectors


def classify(key, question):
    pairs, vectors = index(key)
    q = normal(question)
    if not q or REJECT.search(question):
        raise ValueError("Try a question about the project using the examples below.")
    for label, prompt in pairs:
        if normal(prompt) == q:
            return label
    if re.search(r"\b(?:" + OTHER_TOPICS[key] + r")\b", q):
        raise ValueError("This question is outside this project's scope. Try another project or an example.")
    if OVERVIEW.fullmatch(q) or re.fullmatch(r"(?:can you )?summari[sz]e (?:the )?(?:results|findings|project|study|analysis)",q):
        return "overview"
    if key=="hospital" and re.search(r"\b(?:age|aged|ages)\b|\b\d0\s*[-–]\s*\d9\b", question.lower()):
        return "age"
    if key=="pharma" and re.search(r"prioriti[sz]\w* (?:supplier )?quotes",q):
        return "overview"
    ranks = {}
    if vectors is not None:
        scores = vectors @ routing.get_router()._embed([question])[0]
        minimum, gap = .47, .012
    else:
        words = set(q.split())
        def similarity(prompt):
            other = set(normal(prompt).split())
            return len(words & other) / len(words | other)
        scores = [similarity(prompt) for _, prompt in pairs]
        minimum, gap = .28, .025
    for (label, _), s in zip(pairs, scores):
        ranks[label] = max(ranks.get(label, -1.), float(s))
    first, second = sorted(ranks, key=ranks.get, reverse=True)[:2]
    if ranks[first] < minimum or ranks[first] - ranks[second] < gap:
        raise ValueError("I couldn't match that to a supported analysis. Try one of the questions below.")
    return first


def run(key, question):
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 400:
        raise ValueError("Enter a question of up to 400 characters.")
    question = question.strip()
    if key == "retail":
        return analyst.analyse(question)
    goal = classify(key, question)
    report = module(key).analyse(goal, question)
    report = {**report, "goal": goal, "engine": routing.get_router().name,
              "period": PROJECTS[key].scope, "question": question}
    return report
