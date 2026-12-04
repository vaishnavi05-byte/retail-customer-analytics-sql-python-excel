"""Build and execute the notebook cells without requiring Jupyter at build time."""
import contextlib
import io
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
cells=[]
scope={'PROJECT_ROOT':ROOT}
execution=0


def md(text):
    cells.append({'cell_type':'markdown','metadata':{},'source':text.splitlines(keepends=True)})


def code(text):
    global execution
    execution+=1
    capture=io.StringIO()
    with contextlib.redirect_stdout(capture):
        exec(compile(text,'notebook-cell','exec'),scope)
    cells.append({'cell_type':'code','metadata':{},'source':text.splitlines(keepends=True),
        'execution_count':execution,'outputs':[{'output_type':'stream','name':'stdout','text':capture.getvalue().splitlines(keepends=True)}]})


md('''# Retail customer value and credit analysis

Business question: where should a retail team investigate credit-note exposure and focus customer retention efforts?

This portfolio analysis uses historical UCI Online Retail data, independent SQL/Python reconciliation and explicit denominator rules.

**Reporting window:** 1 December 2010 through 30 November 2011. Amounts are GBP. Credit-note value is not proof of physical returns. Costs are unavailable, so profit is not estimated.
''')
code('''from pathlib import Path
import json
import sqlite3
import pandas as pd

# Works when Jupyter starts in the repository root or notebooks/.
root = globals().get('PROJECT_ROOT', Path.cwd())
if not (root / 'sql').exists():
    root = root.parent
con = sqlite3.connect(f"{(root / 'data/processed/retail.sqlite').as_uri()}?mode=ro", uri=True)
def query(name):
    return pd.read_sql_query((root / 'sql' / name).read_text(), con)
metrics = json.loads((root / 'reports/metrics.json').read_text())
print('SQLite version:', sqlite3.sqlite_version)
print('Source rows:', f"{metrics['source_rows']:,}")
print('Reporting period:', metrics['report_start'], 'to', metrics['report_end_exclusive'], '(exclusive)')
''')
md('''## 1. Audit the source before measuring performance

Keep every raw row in the local classified table. Non-merchandise codes and invalid merchandise events are labeled, not silently deleted. Missing customer IDs remain in sales totals. Exact duplicate-looking rows are retained because the source lacks a unique line-event identifier.
''')
code('''audit = pd.read_sql_query("SELECT classification, COUNT(*) AS rows, SUM(amount_pence)/100.0 AS signed_gbp FROM classified_lines GROUP BY classification", con)
print(audit.to_string(index=False))
print('Duplicate repeated appearances:', metrics['duplicate_rows_all_source'])
print('Sales outside identified-customer analysis:', f"{metrics['unidentified_sales_share']:.2%}")
''')
md('''## 2. Calculate full-month trends with SQL window functions

`LAG` compares complete neighboring months. December 2011 is intentionally excluded because it ends on 9 December. This is net merchandise sales after credit-note events, before costs.
''')
code('''monthly = query('03_monthly_growth.sql')
view = monthly.copy()
for column in ['sales_pence','credit_pence','net_pence']:
    view[column.replace('_pence','_gbp')] = view[column] / 100
print(view[['month','sales_gbp','credit_gbp','net_gbp','mom_net_growth']].round(3).to_string(index=False))
''')
md('''## 3. Quantify concentration and descriptive customer segments

Customer frequency counts invoices, after aggregation from line grain. The highest-spend decile contains exactly ceiling(10% of observed customers), with customer ID breaking ties. RFM scores use percentile ranks so equal values receive equal scores. The high-value inactivity rule is a descriptive shortlist, not a trained churn prediction.
''')
code('''concentration = query('08_customer_concentration.sql')
print(concentration.to_string(index=False))
rfm = query('04_customer_rfm.sql')
segments = rfm.groupby('segment').agg(customers=('customer_id','size'), historical_sales_pence=('monetary_pence','sum'))
segments['historical_sales_gbp'] = segments.pop('historical_sales_pence') / 100
print(segments.sort_values('historical_sales_gbp',ascending=False).to_string())
''')
md('''## 4. Distinguish unobserved months from zero retention

The denominator is the original first-observed-purchase cohort size. Only months present in the reporting period are observable. Month 0 equals 100%. Blank future cells are not zeroes. The December 2010 cohort includes previously existing customers, so it must not be labeled acquired customers.
''')
code('''cohorts = query('05_cohort_retention.sql')
matrix = cohorts.pivot(index='cohort_month',columns='month_age',values='retention')
print((matrix*100).round(1).to_string(na_rep='unobserved'))
assert cohorts.loc[cohorts.month_age.eq(0),'retention'].eq(1).all()
''')
md('''## 5. Use complete follow-up windows for 90-day repeat purchases

A repeat is another positive invoice on a later calendar date within 90 days. Same-day split orders do not count. The customer's entire 90-day window must end before 1 December 2011. This avoids marking recently observed customers as failures before they have had time to return.
''')
code('''repeat = query('06_repeat_90_days.sql')
print(repeat.to_string(index=False))
print('Weighted 90-day repeat rate:', f"{repeat.repeat_customers.sum()/repeat.eligible_customers.sum():.2%}")
''')
md('''## 6. Investigate products without ranking tiny denominators

Credit-note rankings require at least GBP 1,000 positive sales and 10 sale invoices. Credit notes can relate to earlier sales, so ratios may exceed 100%. Product descriptions are examples from observed source rows, not a canonical product master.
''')
code('''products = query('07_product_credit_ranking.sql')
print(products[['stock_code','sale_invoices','sales_pence','credit_pence','credit_value_ratio']].head(10).to_string(index=False))
''')
md('''## 7. Reconcile and challenge the result

The production pipeline independently compares pandas and SQL sales/credit totals for every country-month, using integer pence. These additional SQL checks validate the invoice/customer aggregates. Duplicate and unusually large invoice sensitivity are disclosed instead of silently filtering inconvenient rows.
''')
code('''checks = query('09_reconciliation.sql')
print(checks.to_string(index=False))
assert checks.difference.eq(0).all()
print('Reported net sales GBP:', metrics['net_sales_pence']/100)
print('Net without exact repeated rows GBP:', metrics['net_sales_without_exact_repetitions_pence']/100)
print('Largest sale invoice / positive sales:', f"{metrics['largest_sale_invoice_share']:.2%}")
con.close()
''')
md('''## Recommendation and experiment proposal

Review the largest credit-exposure products with linked original invoices and reason codes. Prioritize service review for high-value accounts. Propose a randomized reactivation pilot for the descriptive inactive group, measuring incremental net sales after contact cost. Improving customer identification would expand the usable customer-analysis population.

These are proposed next steps. No company deployment, uplift, financial savings, profit, causal effect or predictive accuracy is claimed.

Source: Chen, D. (2015). [Online Retail](https://doi.org/10.24432/C5BW33). UCI Machine Learning Repository. CC BY 4.0. See the repository methodology and generated findings for all filtering rules and sensitivities.
''')
notebook={'cells':cells,'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python','version':'3.12'}},'nbformat':4,'nbformat_minor':5}
# Stable cell IDs make the notebook valid nbformat 4.5.
for n,cell in enumerate(cells):
    cell['id']=f'retail-{n:02d}'
(ROOT/'notebooks/retail_analysis.ipynb').write_text(json.dumps(notebook,indent=1)+'\n',encoding='utf-8')
print(f'Executed {execution} notebook code cells successfully')
