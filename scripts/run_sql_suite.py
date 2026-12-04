"""Execute every extended SQL report and fail on contracts or fixture mismatches."""
from pathlib import Path
import json
import sqlite3
import time
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
out=ROOT/'data/processed/sql_suite'
out.mkdir(exist_ok=True)
results=[]
with sqlite3.connect(ROOT/'data/processed/retail.sqlite') as con:
    for file in sorted((ROOT/'sql').glob('*.sql')):
        if int(file.name[:2])<10:
            continue
        start=time.monotonic()
        frame=pd.read_sql_query(file.read_text(),con)
        if file.name.startswith('22_'):
            assert frame.violations.eq(0).all(), frame.loc[frame.violations.ne(0)].to_string()
        if file.name.startswith('23_'):
            assert frame.empty, frame.to_string()
        frame.to_csv(out/(file.stem+'.csv'),index=False)
        results.append({'query':file.name,'rows':len(frame),'executed':True})
        print(file.name,len(frame),'rows',round(time.monotonic()-start,2),'seconds',flush=True)
    bridge=pd.read_csv(out/'14_country_sales_bridge.csv')
    assert bridge.bridge_residual_pence.abs().lt(.0001).all()
    repeat=pd.read_csv(out/'17_complete_repeat_windows.csv')
    core=pd.read_csv(ROOT/'data/processed/repeat_90_days.csv')
    ninety=repeat.loc[repeat.days.eq(90)].iloc[0]
    assert ninety.eligible_customers==core.eligible_customers.sum()
    assert ninety.repeat_customers==core.repeat_customers.sum()
    cohort=pd.read_csv(out/'16_cohort_revenue_retention.csv')
    assert cohort.loc[cohort.month_age.eq(0),'positive_revenue_retention'].eq(1).all()
    assert cohort.customer_retention.between(0,1).all()
    daily=pd.read_csv(out/'12_daily_sales_review.csv')
    assert len(daily)==365
    assert daily.net_pence.sum()==json.loads((ROOT/'reports/metrics.json').read_text())['net_sales_pence']
    mix=pd.read_csv(out/'18_monthly_customer_sales_mix.csv')
    assert mix.sales_pence.sum()==daily.sales_pence.sum()
    assert mix.credit_pence.sum()==daily.credit_pence.sum()
    affinity=pd.read_csv(out/'13_basket_affinity.csv')
    assert affinity.pair_support.between(0,1).all()
    assert affinity.confidence_a_to_b.between(0,1).all()
    assert affinity.confidence_b_to_a.between(0,1).all()
(ROOT/'reports/sql_suite_validation.json').write_text(json.dumps({
    'successful':True,'queries':results,'data_contracts':26,
    'sql_fixture_assertions':28,'cross_query_reconciliations':True
},indent=2)+'\n')
