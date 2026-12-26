"""Render a portable, self-contained report. No remote assets or database connection."""
from html import escape
from pathlib import Path
import json

STYLE = """
*{box-sizing:border-box} body{background:#f4f3ee;margin:0;color:#1b303b;font:16px/1.45 'Segoe UI',Arial,sans-serif}
main{max-width:920px;background:white;margin:32px auto;padding:46px 56px}
header,footer,.line{display:flex;flex-wrap:wrap;gap:8px;justify-content:space-between;align-items:baseline}
header{font-weight:650;text-transform:uppercase;letter-spacing:1.4px;font-size:12px;border-top:4px solid #135e5c;padding-top:13px;color:#135e5c}
h1,h2{font-family:Georgia,serif;letter-spacing:-.025em;color:#102f40;font-weight:normal;margin:0}
h1{font-size:clamp(32px,5vw,45px);line-height:1.12;margin:30px 0 14px}
h2{font-size:24px;line-height:1.15}p{margin:7px 0 12px}
.lead{font-size:18px;color:#415965;margin-bottom:25px}
section{border-top:1px solid #bbc9ca;padding:19px 0 13px;break-inside:avoid}
strong{font-size:24px;color:#096762;font-variant-numeric:tabular-nums}
small,summary,footer{font-size:13px;color:#4a6470}
details{padding-top:4px}summary{cursor:pointer;color:#075e5b;font-weight:600;width:max-content}
summary:hover{text-decoration:underline}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f5f4;padding:14px;font-size:13px}
footer{border-top:2px solid #12394c;margin-top:8px;padding-top:12px}a{color:#08605e}
@media(max-width:740px){main{margin:0;padding:24px}.line{display:block}strong{display:block;margin-top:8px}}
@media print{body{background:white}main{margin:0;padding:0}details{display:none}section{padding:10px 0}h1{margin-top:12px}}
"""


def render(answers):
    result = {a.metric: a for a in answers}
    if set(result) != {"products", "repeat", "inactive", "total", "peak"}:
        raise ValueError("Missing metrics in report. Review the selected questions.")
    products, repeat = result["products"].data, result["repeat"].data
    if products["total"] != result["total"].data["net"]:
        raise ValueError("Product and monthly totals disagree.")
    n = result["products"].params["n"]
    pct = products["leading"] / products["total"]
    rate = repeat["repeat_count"] / repeat["eligible"]
    rows = [
        ("products", f"How concentrated are sales?", f"{pct:.2%}",
         f"Ranked by sales less credits, with SKU as the tie-breaker. Review stock availability for the leading {n} products."),
        ("repeat", "How often do shoppers return?", f"{rate:.2%}",
         "Only customers with a full 90 days of follow-up qualify. A second invoice on the same day does not count."),
        ("inactive", "Who merits a reactivation test?", f"{result['inactive'].data['customers']} customers",
         "These customers ranked in the top spending quartile. Test a targeted offer against a holdout group before estimating any recovered sales."),
        ("total", "How much did the store sell?", f"£{products['total']/100_000_000:.2f}m",
         "All eligible merchandise sales less credit notes, including purchases with no customer ID."),
        ("peak", "When did sales peak?", result["peak"].data["month"],
         "The analysis includes twelve complete months. The incomplete final month of the source file was excluded."),
    ]
    sections = []
    for key, question, value, note in rows:
        a = result[key]
        sql = a.sql + ("\nBindings: " + json.dumps(a.params) if a.params else "")
        sections.append(f"""<section><div class="line"><h2>{escape(question)}</h2><strong>{escape(value)}</strong></div>
<p>{escape(a.summary)}</p><small>{escape(note)}</small>
<details><summary>View SQL</summary><pre>{escape(sql)}</pre></details></section>""")
    content = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Retail performance | Executive brief</title><style>{STYLE}</style>
<main><header><span>Retail performance &nbsp; / &nbsp; Executive brief</span><span>Dec 2010 – Nov 2011</span></header>
<h1>Product mix and repeat purchases</h1>
<p class="lead">The top {n} products generated {pct:.1%} of net sales. Among shoppers with enough follow-up time, {rate:.1%} returned within 90 days.</p>
{''.join(sections)}
<footer><span>Vaishnavi Bopche &nbsp; · &nbsp; Retail Customer Analytics</span>
<span>Derived from <a href="https://doi.org/10.24432/C5BW33">Chen, UCI Online Retail</a> · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a></span></footer></main></html>"""
    return content


def report(answers, dest=None):
    content = render(answers)
    output = Path(dest) if dest else Path(__file__).with_name("executive-brief.html")
    output.write_text(content, encoding="utf-8")
    return output
