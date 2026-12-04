"""Small adversarial fixtures, plus reconciliation of the actual full build."""
import json
from pathlib import Path
import sqlite3
import sys
import unittest
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from pipeline import SOURCE_COLUMNS, prepare, period_lines, database, query, money_pence


def fixture(rows):
    return pd.DataFrame(rows,columns=SOURCE_COLUMNS)


def row(invoice='100',code='12345',qty=2,date='2011-01-01',price=2.5,customer=1,country='UK'):
    return [invoice,code,'Example product',qty,pd.Timestamp(date),price,customer,country]


class BusinessRules(unittest.TestCase):
    def test_money_round_half_up_and_negative(self):
        self.assertEqual(money_pence(3,0.335),101)
        self.assertEqual(money_pence(-3,0.335),-101)

    def test_sale_credit_and_exclusions(self):
        x=prepare(fixture([row(),row('C1',qty=-1),row(code='POST'),row(price=0),row(qty=0),row('C2'),row(qty=-1)]))
        self.assertEqual(x.classification.tolist(),['sale','credit','non_merchandise','nonpositive_price','zero_quantity','positive_cancellation','unmarked_negative'])

    def test_duplicates_retained_and_flagged(self):
        x=prepare(fixture([row(),row()]))
        self.assertEqual(len(x),2)
        self.assertEqual(x.duplicate_flag.tolist(),[0,1])

    def test_missing_id_remains_in_sales_not_customer_population(self):
        con=database(prepare(fixture([row(customer=None),row('101',customer=2)])))
        self.assertEqual(con.execute('SELECT SUM(sales_pence) FROM v_lines').fetchone()[0],1000)
        self.assertEqual(con.execute('SELECT COUNT(*) FROM v_customer_value').fetchone()[0],1)
        con.close()

    def test_full_month_boundaries(self):
        x=prepare(fixture([row(date='2010-11-30 23:59'),row(date='2010-12-01'),row(date='2011-11-30 23:59'),row(date='2011-12-01')]))
        self.assertEqual(len(period_lines(x)),2)

    def test_invoice_grain_prevents_fanout(self):
        con=database(prepare(fixture([row(),row(code='12346'),row('C1',qty=-1)])))
        self.assertEqual(con.execute('SELECT frequency FROM v_customer_value').fetchone()[0],1)
        self.assertEqual(con.execute('SELECT SUM(net_pence) FROM v_invoices').fetchone()[0],750)
        self.assertTrue(query(con,'09_reconciliation.sql').difference.eq(0).all())
        con.close()

    def test_cohort_future_absent_and_observed_zero_present(self):
        con=database(prepare(fixture([row(date='2011-01-01'),row('101',date='2011-02-01',customer=2)])))
        c=query(con,'05_cohort_retention.sql')
        self.assertEqual(len(c),3)
        self.assertEqual(c.loc[(c.cohort_month=='2011-01')&(c.month_age==1),'retention'].iloc[0],0)
        self.assertEqual(c.loc[c.month_age==0,'retention'].tolist(),[1,1])
        con.close()

    def test_repeat_days_90_included_91_excluded_same_day_excluded(self):
        r=[row('1',date='2011-01-01',customer=1),row('2',date='2011-04-01',customer=1),
           row('3',date='2011-01-01',customer=2),row('4',date='2011-04-02',customer=2),
           row('5',date='2011-01-01',customer=3),row('6',date='2011-01-01 12:00',customer=3),
           row('7',date='2011-09-02',customer=4),row('8',date='2011-09-01',customer=5)]
        con=database(prepare(fixture(r)))
        c=query(con,'06_repeat_90_days.sql')
        self.assertEqual(int(c.eligible_customers.sum()),4)
        self.assertEqual(int(c.repeat_customers.sum()),1)
        con.close()

    def test_conflicting_invoice_customer_detected(self):
        con=database(prepare(fixture([row(),row(customer=2)])))
        self.assertEqual(query(con,'09_reconciliation.sql').iloc[-1].difference,1)
        con.close()

    def test_rfm_ties_receive_same_scores(self):
        con=database(prepare(fixture([row('1',customer=1),row('2',customer=2)])))
        c=query(con,'04_customer_rfm.sql')
        self.assertEqual(c.r_score.nunique(),1)
        self.assertEqual(c.f_score.nunique(),1)
        self.assertEqual(c.m_score.nunique(),1)
        con.close()

    def test_fractional_quantity_rejected(self):
        with self.assertRaises(ValueError):
            prepare(fixture([row(qty=1.5)]))

    def test_invoice_timestamp_span_preserved(self):
        con=database(prepare(fixture([row(date='2011-01-01 10:00'),row(code='12346',date='2011-01-01 10:01')])) )
        first,last=con.execute('SELECT first_purchase,last_purchase FROM v_customer_value').fetchone()
        self.assertEqual(first,'2011-01-01 10:00:00')
        self.assertEqual(last,'2011-01-01 10:01:00')
        self.assertEqual(con.execute('SELECT frequency FROM v_customer_value').fetchone()[0],1)
        con.close()


class FullBuild(unittest.TestCase):
    @unittest.skipUnless((ROOT/'data/processed/retail.sqlite').exists(),'Run the full pipeline first')
    def test_full_dataset_reconciliation(self):
        con=sqlite3.connect(ROOT/'data/processed/retail.sqlite')
        self.assertTrue(query(con,'09_reconciliation.sql').difference.eq(0).all())
        m=json.loads((ROOT/'reports/metrics.json').read_text())
        self.assertEqual(m['source_rows'],541909)
        self.assertEqual(con.execute('SELECT SUM(sales_pence-credit_pence) FROM v_lines').fetchone()[0],m['net_sales_pence'])
        c=query(con,'05_cohort_retention.sql')
        self.assertTrue(c.retention.between(0,1).all())
        self.assertTrue(c.loc[c.month_age.eq(0),'retention'].eq(1).all())
        self.assertEqual(c.activity_month.max(),'2011-11')
        con.close()


if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    (ROOT/'reports/validation.json').write_text(json.dumps({
        'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
        'skipped':len(result.skipped),'successful':result.wasSuccessful(),
        'scope':'Business-rule fixtures and actual full-dataset SQL reconciliation'
    },indent=2)+'\n')
    sys.exit(not result.wasSuccessful())
