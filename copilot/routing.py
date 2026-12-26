"""Select an analysis goal, never a SQL string, with local sentence embeddings."""
from __future__ import annotations

from functools import lru_cache
import re

from . import model_setup, retail_copilot as sql

EXAMPLES = (
    "Give me an executive summary",
    "How concentrated are sales among the top 50 SKUs?",
    "How many high value customers are inactive?",
    "What was the 90-day repeat purchase rate?",
    "Which month had the highest net sales?",
    "What were total net sales after credits?",
)
PROMPTS = {
    **sql.PROMPTS,
    "brief": [EXAMPLES[0], "Summarise the business", "How is the store doing?",
              "Give me the key takeaways", "What are the most important metrics?",
              "Give me the retail performance report", "What are the key findings?"],
    "retention": ["Where should we focus customer retention efforts?",
                  "Recommend a customer win-back strategy", "Which customers should we try to win back?",
                  "How can we improve retention?", "Show repeat purchase and reactivation opportunities"],
    "trend": ["Show monthly sales trends", "When did revenue grow the most?", "How have monthly sales trended?", "Monthly sales",
              "Which month had the largest increase in revenue?", "When was the biggest sales increase?",
              "Explain the biggest monthly change in net sales", "Compare sales month by month"],
    "cohorts": ["Compare repeat purchase rates by cohort", "Which cohorts came back?",
                "Which group of new customers was most likely to return?"],
    "segments": ["Show the RFM segments", "Compare all customer segments by spend",
                 "How many customers are there?", "How many unique customers did we have?",
                 "Which customer group spent the most?", "Break down the customer base"],
}
PROMPTS["inactive"] = [*PROMPTS["inactive"], "How many valuable customers stopped shopping?",
                       "Who should we re-engage?", "What was the reactivation opportunity?"]
PROMPTS["products"] = [*PROMPTS["products"], EXAMPLES[1], "Top 100 SKU", "Top 100 products",
                       "How dependent are we on our bestsellers?"]
PROMPTS["repeat"] = [*PROMPTS["repeat"], "Repeat purchase rate", "How many shoppers came back?", "How often did people reorder?"]
PROMPTS["total"] = [*PROMPTS["total"], "Total sales", "Sales after refunds", "Tell me our turnover",
                    "How much revenue was generated?",
                    "How much money came in after returns?"]
UNSUPPORTED = ("Ask about net sales, monthly trends, top SKUs, repeat purchases, "
               "RFM segments, inactive customers or an executive summary. "
               "Only the full reporting period and all markets are available.")

# Never guess a date, geography, financial measure or unsupported level of detail.
BLOCKED = re.compile(
    r"[;=/*@]|--|\b(?:delete|insert|alter|attach|drop|pragma|update|select|union|table|password|"
    r"ignore|email|phone|addresses?|names?|ids?|customers? list|individual|specific|personal|"
    r"profit\w*|margin\w*|campaign\w*|redemption\w*|lift|forecast\w*|predict\w*|future|"
    r"late|delays?|deliver\w*|savings?|saved|patients?|readmission\w*|hospital\w*|drugs?|medicaid|"
    r"last year|today|yesterday|quarter\w*|daily|weekly|yearly|tomorrow|target revenue|"
    r"january|february|march|april|may|june|july|august|september|october|november|december|"
    r"jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec|gross|average|"
    r"countries|country|regions?|territor\w*|locations?|cities|market|uk|usa|france|germany|"
    r"europe|asia|india|canada|spain|australia|japan|britain|united kingdom|"
    r"excluding|except|bottom|lowest|worst|least popular|stock levels?|suppliers?|costs?|shipping|"
    r"most valuable customer|(?:refund|return) rate|top customer|number of skus|"
    r"how many (?:unique |different )?(?:skus|products|items)|returns? policy)\b", re.I)
SCOPE = re.compile(r"\b(?:in|from|for|during|within|by|across)\s+(?!(?:the|a|our|all|top|net|sales|revenue|"
                   r"reactivation|credits|at|over|high|each|month|spend|cohort|segment|value|customers?|"
                   r"products?|sku\w*|90|store|this|that|repeat|my|retention|after)\b)\w+", re.I)


def validate_question(question: str):
    if not isinstance(question, str) or not question.strip() or len(question) > 400:
        raise ValueError("Please enter a question of up to 400 characters.")
    if BLOCKED.search(question) or SCOPE.search(question):
        raise ValueError(UNSUPPORTED)


class LocalRouter:
    """CPU-only nearest-example inference. Do not send questions or rows to a provider."""
    def __init__(self, mode="auto"):
        if mode not in {"auto", "local", "minilm"}:
            raise ValueError("Expected auto, local or minilm.")
        self.name = "Local TF-IDF"
        self.texts = [(label, q) for label, items in PROMPTS.items() for q in items]
        if mode == "local":
            return
        paths = model_setup.paths()
        if not all(p.is_file() for p in paths) and mode == "auto":
            return
        if not all(model_setup.verified(p, *info) for p, info in zip(paths, model_setup.FILES.values())):
            raise RuntimeError("Missing or invalid MiniLM files. Run python -m copilot.model_setup.")
        try:
            import onnxruntime as ort
            from tokenizers import Tokenizer
        except ImportError as error:
            if mode == "auto":
                return
            raise RuntimeError("Install the local model requirements.") from error
        self.tokens = Tokenizer.from_file(str(paths[0]))
        self.tokens.enable_truncation(max_length=128)
        self.tokens.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(paths[1]), options, providers=["CPUExecutionProvider"])
        self.vectors = self._embed([q for _, q in self.texts])
        self.name = "Local MiniLM"

    def _embed(self, sentences):
        import numpy as np
        enc = self.tokens.encode_batch(sentences)
        feed = {key: np.array([getattr(t, attr) for t in enc], dtype=np.int64)
                for key, attr in (("input_ids", "ids"), ("attention_mask", "attention_mask"),
                                  ("token_type_ids", "type_ids"))}
        hidden = self.session.run(None, feed)[0]
        mask = feed["attention_mask"][..., None]
        pooled = (hidden * mask).sum(1) / mask.sum(1).clip(min=1)
        return pooled / np.linalg.norm(pooled, axis=1, keepdims=True).clip(min=1e-9)

    def route(self, question):
        validate_question(question)
        q = " ".join(question.lower().split())
        if (re.search(r"\b(?:month|monthly)\b", q) and
                re.search(r"\b(?:repeat|returning|retention|reordered|bought again|came back)\b", q)
                and "cohort" not in q):
            raise ValueError("Monthly repeat counts are unavailable. Try comparing 90-day repeat purchase rates by cohort.")
        if re.fullmatch(r"(?:how many|total|number of|count of) (?:(?:unique|different|identified|distinct|total) )?"
                        r"(?:customers|buyers|shoppers)(?: are there| did we have| do we have| in total)?[?.]?", q):
            return "segments", {}
        match = re.search(r"\btop(?:\s+|-)(\d{1,4})\b", q)
        numbers = re.findall(r"\d+", q)
        if match and not 1 <= int(match[1]) <= 1000:
            raise ValueError("Use a top SKU count between 1 and 1,000.")
        if re.search(r"\btop[\s-]+\d", q) and not match:
            raise ValueError("Use a top SKU count between 1 and 1,000.")
        if re.search(r"\btop\s*\d+\s*%|\btop\s*-\s*\d+\s*%", q):
            raise ValueError("A top SKU count is required, not a percentage.")
        if re.search(r"\b(?:list|names|which|what are)\b.*\b(?:skus?|products?|items?)\b", q):
            raise ValueError("Ask what share of sales the top N products generated.")
        if re.search(r"\b(?:top|leading)\s+\d+\s+(?:customers?|shoppers?|buyers?)\b", q):
            raise ValueError(UNSUPPORTED)
        normal = re.sub(r"\btop[\s-]+\d+\b", "top 100", q)
        if self.name == "Local MiniLM":
            sims = self.vectors @ self._embed([normal])[0]
            ranks = {}
            for (label, _), score in zip(self.texts, sims):
                ranks[label] = max(float(score), ranks.get(label, -1.))
            top, other = sorted(ranks, key=ranks.get, reverse=True)[:2]
            if ranks[top] < .48 or ranks[top] - ranks[other] < .015:
                raise ValueError(UNSUPPORTED)
        else:
            top = self._lexical(normal)
        # Explicit units and reporting scopes take precedence over similarity.
        if "cohort" in q:
            top = "cohorts"
        elif re.search(r"\b(?:rfm|segments|segmentation)\b", q) and "inactive" not in q:
            top = "segments"
        elif re.search(r"\b(?:trend|trends|growth|grew|grow|increase|month by month|monthly change)\b", q):
            top = "trend"
        elif re.search(r"\b(?:90[ -]?day|repeat purchase|bought again|repeat rate)", q) and top == "retention" and "reactivation" not in q:
            top = "repeat"
        if numbers:
            if top == "products" and match and numbers == [match[1]]:
                return top, {"n": int(match[1])}
            if match or top not in ("repeat", "inactive", "cohorts", "retention") or numbers != ["90"]:
                raise ValueError(UNSUPPORTED)
        return top, {"n": 100} if top == "products" else {}

    @staticmethod
    def _lexical(q):
        for pattern, name in [
            (r"executive|summary|summari[sz]e|key findings|store doing|performance report|takeaways|important metrics", "brief"),
            (r"win[ -]?back|improve retention|retention efforts|reactivation opportunities", "retention"),
            (r"cohort|group of new customers", "cohorts"),
            (r"rfm|segments|customer group|customer base|unique customers", "segments"),
            (r"monthly sales$|trend|grow|increase|monthly change|month by month", "trend"),
            (r"bestsellers?", "products"),
            (r"turnover|sales after refunds|money came in after returns|^total sales$|revenue was generated", "total"),
            (r"^repeat purchase rate$", "repeat"),
            (r"reactivation opportunity", "inactive"),
            (r"reorder|came back", "repeat"),
            (r"re-engage|stopped shopping", "inactive"),
        ]:
            if re.search(pattern, q):
                return name
        return sql.classify(q)


@lru_cache(maxsize=1)
def get_router():
    return LocalRouter()
