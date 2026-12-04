"""Rebuild the SQLite analysis and published evidence from the original UCI file."""
from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
from pathlib import Path
import re
import sqlite3

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
START, END = '2010-12-01', '2011-12-01'
SOURCE_COLUMNS = ['InvoiceNo','StockCode','Description','Quantity','InvoiceDate','UnitPrice','CustomerID','Country']


def money_pence(quantity, price):
    return int((Decimal(str(quantity))*Decimal(str(price))*100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))


def prepare(raw):
    """Retain every source row; exclusions are explicit mutually exclusive labels."""
    raw = raw.copy()
    if list(raw.columns) != SOURCE_COLUMNS:
        raise ValueError('Unexpected source schema')
    if raw[['InvoiceNo','StockCode','Quantity','InvoiceDate','UnitPrice','Country']].isna().any().any():
        raise ValueError('Missing required transaction field')
    if not (raw.Quantity % 1 == 0).all():
        raise ValueError('Non-integral quantity')
    out = pd.DataFrame(index=raw.index)
    out['source_row'] = np.arange(len(raw))+2  # Excel header is row 1
    out['invoice_no'] = raw.InvoiceNo.astype(str).str.strip().str.upper()
    out['stock_code'] = raw.StockCode.astype(str).str.strip().str.upper()
    out['description'] = raw.Description.fillna('').astype(str).str.strip()
    out['quantity'] = raw.Quantity.astype('int64')
    out['invoice_date'] = pd.to_datetime(raw.InvoiceDate).dt.strftime('%Y-%m-%d %H:%M:%S')
    out['unit_price'] = pd.to_numeric(raw.UnitPrice)
    out['customer_id'] = raw.CustomerID.map(lambda x: None if pd.isna(x) else str(int(x)))
    out['country'] = raw.Country.astype(str).str.strip()
    prices = {(q,p): money_pence(q,p) for q,p in zip(out.quantity,out.unit_price)}
    out['amount_pence'] = [prices[(q,p)] for q,p in zip(out.quantity,out.unit_price)]
    merchandise = out.stock_code.str.fullmatch(r'\d{5}[A-Z]{0,2}')
    cancel = out.invoice_no.str.startswith('C')
    out['classification'] = np.select(
        [~merchandise, out.unit_price<=0, out.quantity==0,
         cancel & (out.quantity>0), cancel & (out.quantity<0),
         (~cancel) & (out.quantity<0)],
        ['non_merchandise','nonpositive_price','zero_quantity','positive_cancellation','credit','unmarked_negative'],
        default='sale')
    # Exact repetitions may be legitimate. Keep them and disclose sensitivity.
    out['duplicate_flag'] = raw.duplicated(keep='first').astype(int)
    return out


def period_lines(prepared):
    return prepared.loc[prepared.classification.isin(['sale','credit']) &
                        prepared.invoice_date.ge(START) & prepared.invoice_date.lt(END)].copy()


def database(prepared, path=':memory:'):
    con = sqlite3.connect(path)
    con.executescript((ROOT/'sql/00_schema.sql').read_text())
    prepared.to_sql('classified_lines', con, if_exists='append', index=False, chunksize=10000)
    con.executescript((ROOT/'sql/01_views.sql').read_text())
    return con


def query(con, name):
    return pd.read_sql_query((ROOT/'sql'/name).read_text(), con)


def run():
    prepared_dir, reports = ROOT/'data/processed', ROOT/'reports'
    prepared_dir.mkdir(parents=True, exist_ok=True)
    reports.mkdir(parents=True, exist_ok=True)
    source = ROOT/'data/raw/Online Retail.xlsx'
    if not source.exists():
        raise FileNotFoundError('Run python scripts/download_data.py first')
    raw = pd.read_excel(source, engine='openpyxl')
    prepared = prepare(raw)
    dbpath = prepared_dir/'retail.sqlite'
    # Rebuild only the project-owned database, never an arbitrary input path.
    if dbpath.exists():
        dbpath.unlink()
    con = database(prepared, dbpath)
    outputs = {}
    for name, filename in [
        ('monthly_country','02_monthly_country.sql'),('monthly_growth','03_monthly_growth.sql'),
        ('customer_rfm','04_customer_rfm.sql'),('cohort_retention','05_cohort_retention.sql'),
        ('repeat_90_days','06_repeat_90_days.sql'),('product_credits','07_product_credit_ranking.sql'),
        ('customer_concentration','08_customer_concentration.sql'),('reconciliation','09_reconciliation.sql')]:
        df = query(con, filename)
        df.to_csv(prepared_dir/(name+'.csv'), index=False)
        outputs[name] = df
    assert outputs['reconciliation'].difference.eq(0).all(), 'SQL reconciliation failed'
    active = period_lines(prepared)
    sale = active.loc[active.classification.eq('sale')]
    credits = active.loc[active.classification.eq('credit')]
    # Independent pandas aggregation, compared with SQL for every country-month.
    independent = active.assign(month=active.invoice_date.str[:7],
        sales_pence=np.where(active.classification.eq('sale'),active.amount_pence,0),
        credit_pence=np.where(active.classification.eq('credit'),-active.amount_pence,0))
    independent = independent.groupby(['month','country'])[['sales_pence','credit_pence']].sum().sort_index()
    actual = outputs['monthly_country'].set_index(['month','country'])[['sales_pence','credit_pence']].sort_index()
    pd.testing.assert_frame_equal(independent, actual, check_dtype=False)
    rfm = outputs['customer_rfm']
    sales = int(sale.amount_pence.sum())
    credit = int(-credits.amount_pence.sum())
    unknown_sales = int(sale.loc[sale.customer_id.isna(),'amount_pence'].sum())
    top = outputs['customer_concentration'].iloc[0]
    repeated = outputs['repeat_90_days']
    risk = rfm.loc[rfm.segment.eq('High value inactive')]
    duplicate_delta = int(active.loc[active.duplicate_flag.eq(1),'amount_pence'].sum())
    sale_invoice_values = sale.groupby('invoice_no').amount_pence.sum().sort_values(ascending=False)
    summary = {
        'source_rows':len(raw),'report_start':START,'report_end_exclusive':END,
        'source_min_date':str(raw.InvoiceDate.min()),'source_max_date':str(raw.InvoiceDate.max()),
        'eligible_period_lines':len(active),'gross_sales_pence':sales,'credit_value_pence':credit,
        'net_sales_pence':sales-credit,'credit_value_ratio':credit/sales,
        'sale_invoices':int(sale.invoice_no.nunique()),'identified_customers':len(rfm),
        'unidentified_sales_pence':unknown_sales,'unidentified_sales_share':unknown_sales/sales,
        'top_decile_customer_share':float(top.top_decile_share),
        'top_decile_customer_count':int(top.top_decile_customers),
        'high_value_inactive_customers':len(risk),
        'high_value_inactive_historical_sales_pence':int(risk.monetary_pence.sum()),
        'repeat_90d_eligible':int(repeated.eligible_customers.sum()),
        'repeat_90d_customers':int(repeated.repeat_customers.sum()),
        'repeat_90d_rate':float(repeated.repeat_customers.sum()/repeated.eligible_customers.sum()),
        'duplicate_rows_all_source':int(prepared.duplicate_flag.sum()),
        'net_sales_without_exact_repetitions_pence':sales-credit-duplicate_delta,
        'largest_sale_invoice_pence':int(sale_invoice_values.iloc[0]),
        'largest_sale_invoice_share':float(sale_invoice_values.iloc[0]/sales),
        'source_workbook_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
    }
    (reports/'metrics.json').write_text(json.dumps(summary,indent=2)+'\n')
    audit = prepared.groupby('classification').agg(rows=('source_row','size'),signed_amount_pence=('amount_pence','sum')).reset_index()
    audit.to_csv(reports/'cleaning_audit.csv', index=False)
    country = active.assign(net_pence=active.amount_pence).groupby('country').net_pence.sum().sort_values(ascending=False)
    country.to_csv(prepared_dir/'country_net_sales.csv')
    # Rounded GBP only at the Excel presentation boundary; pence remain canonical.
    workbook_input = {
        'monthly_country': outputs['monthly_country'].to_dict('records'),
        'customers': rfm.to_dict('records'),
        'cohorts': outputs['cohort_retention'].to_dict('records'),
        'metrics':summary,
    }
    (prepared_dir/'workbook_input.json').write_text(json.dumps(workbook_input,indent=2)+'\n')
    build_findings(summary, outputs, country)
    con.close()
    print(json.dumps(summary, indent=2))


def build_findings(m, outputs, country):
    fmt = lambda p: f'GBP {p/100:,.2f}'
    trend = outputs['monthly_growth']
    best = trend.loc[trend.net_pence.idxmax()]
    top_product = outputs['product_credits'].iloc[0]
    text = f'''# Findings and recommended next steps

Reporting window: 1 December 2010 to 30 November 2011. Historical portfolio analysis.

## Sales and credits

The source has {m['source_rows']:,} rows. The reporting population retains {m['eligible_period_lines']:,} eligible merchandise lines. Positive sales total **{fmt(m['gross_sales_pence'])}**, credit-note value totals **{fmt(m['credit_value_pence'])}**, and their difference is **{fmt(m['net_sales_pence'])}**. Credit value is **{m['credit_value_ratio']:.2%}** of positive sales value. This is an event-period ratio: credits are not linked to original purchases and it is not a unit return probability.

The highest net-sales month is **{best['month']}**, at **{fmt(best.net_pence)}**. December 2011 is excluded because the file stops on 9 December. Comparing it with a full November would create a misleading decline.

## Customer concentration and repeat purchasing

The {m['top_decile_customer_count']:,} customers in the largest-spend decile account for **{m['top_decile_customer_share']:.2%}** of identified-customer positive sales. Anonymous sales represent **{m['unidentified_sales_share']:.2%}** of all positive sales, so customer findings do not cover the entire revenue base.

**{m['repeat_90d_customers']:,} of {m['repeat_90d_eligible']:,} eligible customers ({m['repeat_90d_rate']:.2%})** made another positive invoice on a later calendar date within 90 days of their first observed purchase. Customers without a complete follow-up window are excluded. First observed purchase is not proof of acquisition.

The descriptive inactivity rule identifies **{m['high_value_inactive_customers']:,} customers** with at least 90 days since their last purchase and spend at or above the 75th percentile. They previously generated **{fmt(m['high_value_inactive_historical_sales_pence'])}** in positive sales. Historical spend is not a forecast of recoverable revenue and inactivity is not proven churn.

## Decisions to investigate

1. Review credit-note reasons for product **{top_product.stock_code}**, which has a **{top_product.credit_value_ratio:.2%}** credit-value ratio among products meeting the GBP 1,000 and 10-invoice minimums. Check bulk adjustments and original invoices before changing product policy.
2. Propose a small, randomized reactivation pilot among the high-value inactive group. Use incremental net sales after contact cost and opt-outs as success measures. No uplift is claimed from this observational data.
3. Improve customer identification at checkout. {fmt(m['unidentified_sales_pence'])} in sales is outside customer-level analysis.
4. Protect high-value accounts with service review, while checking wholesale versus retail behavior. Revenue concentration alone does not measure profitability.

## Sensitivity and limitations

Exact duplicate-looking rows are retained because no line ID proves they are ingestion errors. Dropping repeated appearances would change net sales from {fmt(m['net_sales_pence'])} to {fmt(m['net_sales_without_exact_repetitions_pence'])}. The largest positive invoice is {fmt(m['largest_sale_invoice_pence'])} ({m['largest_sale_invoice_share']:.2%} of positive sales). Review unusually large transactions rather than silently removing them.

Costs, delivery dates, marketing exposure, consent and linked return reasons are unavailable. Therefore the project does not estimate profit, delivery performance, causal promotion impact or predictive churn accuracy. Non-merchandise codes, nonpositive prices, zero quantities, positive cancellations and unmarked negative adjustments are outside the merchandise-sales definition. See `cleaning_audit.csv` for their separate counts and signed values.

## Reproduction evidence

SQL and pandas reconcile every country-month sales and credit total exactly in integer pence. The invoice-grain join and identified-customer totals reconcile independently. Tests cover classification, money rounding, time cutoffs, grain, cohort censoring and repeat-window boundaries. See `validation.json` for the current test result.

Source: Chen, D. (2015). Online Retail. UCI Machine Learning Repository. https://doi.org/10.24432/C5BW33. CC BY 4.0. Derived data is filtered, classified and aggregated as described above.
'''
    (ROOT/'reports/findings.md').write_text(text,encoding='utf-8')


if __name__ == '__main__':
    run()
