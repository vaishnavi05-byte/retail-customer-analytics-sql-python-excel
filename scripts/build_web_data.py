"""Export the existing analytical snapshot for the interactive browser edition.

Uses Python's standard library. Financial inputs remain integer minor units;
browser filters aggregate at the original exported grain. Run from any folder.
"""
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'web'


def csv_rows(relative):
    with (ROOT / relative).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def pack(rows):
    columns = list(rows[0])
    return {'columns': columns, 'rows': [[r[c] for c in columns] for r in rows]}


def minor(value):
    return int((Decimal(value) * 100).quantize(Decimal('1')))


def build():
    config = json.loads((WEB / 'config.json').read_text(encoding='utf-8'))
    kind = config['kind']
    payload = {}
    if kind == 'margin':
        path = 'data/powerbi/FactOrders.csv'
        rows = [dict(id=r['order_id'], date=r['order_date'], month=r['month'],
                     region=r['region'], channel=r['channel'], category=r['category'],
                     sales=int(r['net_sales_paise']), contribution=int(r['contribution_before_marketing_paise']),
                     exposure=int(r['negative_contribution_paise']), mature=int(r['return_mature']),
                     scenario_base=int(r['scenario_return_base_paise']),
                     returned=int(r['return_flag']), late=int(r['late_flag']),
                     eligible=int(r['delivery_eligible']), payment=r['payment_method'],
                     status=r['status']) for r in csv_rows(path)]
        assert len(rows) == 30000
        assert sum(r['sales'] for r in rows) == 14262289300
        assert sum(r['contribution'] for r in rows) == 6130249737
        assert sum(r['exposure'] for r in rows) == 469991163
        assert sum(r['contribution'] < 0 for r in rows) == 4159
        assert sum(r['mature'] for r in rows) == 26301
    elif kind == 'olist':
        path = 'data/processed/dashboard_orders.csv'
        rows = [dict(id=r['order_id'], date=r['purchase_date'], month=r['purchase_month'],
                     year=r['purchase_year'], region=r['customer_state'],
                     sales=minor(r['merchandise_value']), items=int(r['item_count']),
                     eligible=int(r['delivery_eligible']), late=int(r['late_order']),
                     delivery_seconds=int(r['eligible_delivery_seconds'] or 0),
                     delivery_status=('Not eligible' if r['delivery_eligible']=='0' else
                                      'Late' if r['late_order']=='1' else 'On time'))
                for r in csv_rows(path)]
        assert len(rows) == 96478
        assert sum(r['sales'] for r in rows) == 1322149811
        assert sum(r['eligible'] for r in rows) == 96470
        assert sum(r['late'] for r in rows) == 6534
        assert sum(r['items'] for r in rows) == 110197
        assert len(set(r['region'] for r in rows)) == 27
    else:
        path = 'data/processed/monthly_country.csv'
        rows = [dict(month=r['month'], region=r['country'], sales=int(r['sales_pence']),
                     credits=int(r['credit_pence']), invoices=int(r['sale_invoices']))
                for r in csv_rows(path)]
        customers = [dict(id=r['customer_id'], segment=r['segment'],
                          recency_days=int(r['recency_days']), frequency=int(r['frequency']),
                          sales=int(r['monetary_pence']), first_purchase=r['first_purchase'],
                          last_purchase=r['last_purchase'], r_score=int(r['r_score']),
                          f_score=int(r['f_score']), m_score=int(r['m_score']))
                     for r in csv_rows('data/processed/customer_rfm.csv')]
        cohorts = [{k: int(v) if k in {'month_age','cohort_size','active_customers'} else
                    float(v) if k=='retention' else v for k,v in r.items()}
                   for r in csv_rows('data/processed/cohort_retention.csv')]
        assert sum(r['sales'] for r in rows) == 965554463
        assert sum(r['credits'] for r in rows) == 30459742
        assert len(customers) == 4293
        assert all(r['active_customers'] <= r['cohort_size'] for r in cohorts)
        payload.update(customers=pack(customers), cohorts=pack(cohorts))
        repeat = [dict(month=r['first_purchase_month'], eligible=int(r['eligible_customers']),
                       repeat=int(r['repeat_customers']))
                  for r in csv_rows('data/processed/repeat_90_days.csv')]
        count = {key: sum(r[key] for r in repeat) for key in ('eligible', 'repeat')}
        source = csv_rows('data/processed/customer_concentration.csv')[0]
        concentration = {k: int(source[k]) for k in
                         ('customers', 'top_decile_customers', 'top_decile_sales_pence', 'identified_sales_pence')}
        assert count == {'eligible': 3321, 'repeat': 1496}
        assert concentration['customers'] == len(customers)
        assert concentration['identified_sales_pence'] == sum(r['sales'] for r in customers)
        assert sum(r['segment'] == 'High value inactive' for r in customers) == 108
        analysis = dict(repeat90=count, cohort90=repeat, concentration=concentration)
        model = ROOT / 'reports/repeat_purchase_model.json'
        if model.exists():
            analysis['repeatModel'] = json.loads(model.read_text(encoding='utf-8'))
        (WEB / 'analysis-data.json').write_text(
            json.dumps(analysis, separators=(',', ':')) + '\n', encoding='utf-8')
    payload['orders'] = pack(rows)
    payload['provenance'] = {'source': path, 'source_sha256': hashlib.sha256((ROOT/path).read_bytes().replace(b'\r\n', b'\n')).hexdigest(),
                             'grain': 'month-country' if kind=='retail' else 'order',
                             'financial_unit': 'integer minor units', 'snapshot': config['period']}
    WEB.mkdir(exist_ok=True)
    target = WEB / 'data.json'
    target.write_text(json.dumps(payload,separators=(',',':'),ensure_ascii=False)+'\n',encoding='utf-8')
    print(f"Verified {kind}: {len(rows):,} records, {target.stat().st_size:,} bytes")


if __name__ == '__main__':
    build()
