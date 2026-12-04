-- Self-contained SQL regression fixtures. Expected output: zero failure rows.
-- These adversarial examples exercise grain, eligibility, censoring, ranking,
-- conditional denominators, medians and a net-sales change decomposition.
-- No production data is mutated. Fixture values use integer pence.
WITH
fixture_lines(invoice,customer,day,stock,quantity,amount_pence,event) AS (
    VALUES
      ('A','1','2011-01-01','P1',1,1000,'sale'),
      ('A','1','2011-01-01','P2',1,2000,'sale'),
      ('B','1','2011-04-01','P1',1,1000,'sale'),
      ('C','2','2011-01-01','P1',1,1000,'sale'),
      ('D','2','2011-04-02','P1',1,1000,'sale'),
      ('E','3','2011-01-01','P1',1,1000,'sale'),
      ('F','3','2011-01-01','P2',1,2000,'sale'),
      ('G','4','2011-09-01','P1',1,1000,'sale'),
      ('H','5','2011-09-02','P1',1,1000,'sale'),
      ('J',NULL,'2011-01-01','P1',1,500,'sale'),
      ('K','6','2011-11-30','P1',1,1000,'sale'),
      ('L','6','2011-12-01','P1',1,99900,'sale'),
      ('CA','1','2011-02-01','P1',-1,-1000,'credit'),
      ('CB',NULL,'2011-02-01','P1',-1,-500,'credit'),
      ('CC','99','2011-02-01','P1',-1,-700,'credit')
), eligible AS (
    SELECT * FROM fixture_lines WHERE day>='2010-12-01' AND day<'2011-12-01'
), invoices AS (
    SELECT invoice,MIN(customer) AS customer,MIN(day) AS day,
           SUM(CASE WHEN event='sale' THEN amount_pence ELSE 0 END) AS sales_pence,
           SUM(CASE WHEN event='credit' THEN -amount_pence ELSE 0 END) AS credit_pence
    FROM eligible GROUP BY invoice
), customer_values AS (
    SELECT customer,MIN(day) AS first_day,MAX(day) AS last_day,
           COUNT(*) AS frequency,SUM(sales_pence) AS monetary_pence
    FROM invoices WHERE customer IS NOT NULL AND sales_pence>0 GROUP BY customer
), repeat_flags AS (
    SELECT c.customer,MAX(CASE WHEN i.day>c.first_day AND i.day<=date(c.first_day,'+90 days')
                             THEN 1 ELSE 0 END) AS repeated
    FROM customer_values c LEFT JOIN invoices i ON i.customer=c.customer AND i.sales_pence>0
    WHERE date(c.first_day,'+90 days')<'2011-12-01'
    GROUP BY c.customer
), tie_values(customer,recency,frequency,spend) AS (
    VALUES('1',10,2,1000),('2',10,2,1000),('3',30,1,500),('4',60,1,100)
), tied_scores AS (
    SELECT *,PERCENT_RANK() OVER(ORDER BY recency DESC) AS r_pct,
             PERCENT_RANK() OVER(ORDER BY frequency) AS f_pct,
             PERCENT_RANK() OVER(ORDER BY spend) AS m_pct
    FROM tie_values
), median_values(value) AS (VALUES(10),(20),(30),(40)),
median_ranked AS (
    SELECT value,ROW_NUMBER() OVER(ORDER BY value) AS rn,COUNT(*) OVER() AS n
    FROM median_values
), median_result AS (
    SELECT AVG(1.0*value) AS median_value FROM median_ranked
    WHERE rn IN (CAST((n+1)/2 AS INTEGER),CAST((n+2)/2 AS INTEGER))
), concentration_fixture(customer,spend) AS (
    VALUES('01',100),('02',100),('03',100),('04',100),('05',100),('06',100),
          ('07',100),('08',100),('09',100),('10',100),('11',100)
), concentration_ranked AS (
    SELECT *,ROW_NUMBER() OVER(ORDER BY spend DESC,customer) AS rn,COUNT(*) OVER() AS n
    FROM concentration_fixture
), dates(first_day,next_day,expected_eligible,expected_repeat) AS (
    VALUES('2011-09-01','2011-11-30',1,1),
          ('2011-09-02','2011-11-30',0,1),
          ('2011-01-01','2011-04-01',1,1),
          ('2011-01-01','2011-04-02',1,0),
          ('2011-01-01','2011-01-01',1,0),
          ('2011-01-01',NULL,1,0)
), date_checks AS (
    SELECT *,CASE WHEN date(first_day,'+90 days')<'2011-12-01' THEN 1 ELSE 0 END AS eligible_flag,
           CASE WHEN next_day>first_day AND next_day<=date(first_day,'+90 days') THEN 1 ELSE 0 END AS repeat_flag
    FROM dates
), change_fixture(name,base_count,current_count,base_sales,current_sales,base_credits,current_credits) AS (
    VALUES('Both periods',10,12,10000,18000,1000,2000),
          ('New country',0,4,0,4000,0,100),
          ('No current sales',10,0,10000,0,100,50),
          ('Credits only',0,0,0,0,0,400)
), effects AS (
    SELECT *,CASE WHEN base_count>0 THEN (current_count-base_count)*1.0*base_sales/base_count ELSE 0 END AS volume_effect,
           CASE WHEN base_count>0 AND current_count>0
                THEN current_sales-current_count*1.0*base_sales/base_count ELSE 0 END AS aov_effect,
           CASE WHEN base_count=0 THEN current_sales ELSE 0 END AS new_effect,
           current_credits-base_credits AS credit_change,
           current_sales-current_credits-base_sales+base_credits AS net_change
    FROM change_fixture
), duplicate_fixture(invoice,stock,quantity,pence) AS (
    VALUES('1','A',1,100),('1','A',1,100),('1','B',1,200)
), duplicate_ranked AS (
    SELECT *,ROW_NUMBER() OVER(PARTITION BY invoice,stock,quantity,pence ORDER BY invoice) AS appearance
    FROM duplicate_fixture
), month_grid(cohort,activity,active,cohort_size) AS (
    VALUES('2011-01','2011-01',3,3),('2011-01','2011-02',0,3),('2011-02','2011-02',2,2)
), checks AS (
    SELECT 'invoice_grain_sales' AS test_name,
           (SELECT sales_pence FROM invoices WHERE invoice='A') AS actual,3000 AS expected
    UNION ALL SELECT 'frequency_counts_invoices_not_lines',
           (SELECT frequency FROM customer_values WHERE customer='1'),2
    UNION ALL SELECT 'credit_only_customer_excluded_from_value',
           (SELECT COUNT(*) FROM customer_values WHERE customer='99'),0
    UNION ALL SELECT 'unknown_customer_not_imputed',
           (SELECT COUNT(*) FROM customer_values WHERE customer IS NULL),0
    UNION ALL SELECT 'unknown_customer_sales_retained',
           (SELECT SUM(sales_pence) FROM invoices WHERE customer IS NULL),500
    UNION ALL SELECT 'unknown_customer_credits_retained',
           (SELECT SUM(credit_pence) FROM invoices WHERE customer IS NULL),500
    UNION ALL SELECT 'partial_month_boundary_excluded',
           (SELECT COUNT(*) FROM eligible WHERE invoice='L'),0
    UNION ALL SELECT 'last_full_day_included',
           (SELECT COUNT(*) FROM eligible WHERE invoice='K'),1
    UNION ALL SELECT '90_day_eligibility_count',
           (SELECT COUNT(*) FROM repeat_flags),4
    UNION ALL SELECT 'day_90_repeat_included',
           (SELECT repeated FROM repeat_flags WHERE customer='1'),1
    UNION ALL SELECT 'day_91_repeat_excluded',
           (SELECT repeated FROM repeat_flags WHERE customer='2'),0
    UNION ALL SELECT 'same_day_split_not_repeat',
           (SELECT repeated FROM repeat_flags WHERE customer='3'),0
    UNION ALL SELECT 'first_day_september_eligible',
           (SELECT COUNT(*) FROM repeat_flags WHERE customer='4'),1
    UNION ALL SELECT 'second_day_september_ineligible',
           (SELECT COUNT(*) FROM repeat_flags WHERE customer='5'),0
    UNION ALL SELECT 'date_boundary_matrix',
           (SELECT COUNT(*) FROM date_checks WHERE eligible_flag<>expected_eligible OR repeat_flag<>expected_repeat),0
    UNION ALL SELECT 'identical_rfm_values_tie',
           (SELECT COUNT(DISTINCT r_pct||':'||f_pct||':'||m_pct) FROM tied_scores WHERE customer IN ('1','2')),1
    UNION ALL SELECT 'even_count_median',
           (SELECT median_value FROM median_result),25
    UNION ALL SELECT 'ceil_top_decile_size',
           (SELECT COUNT(*) FROM concentration_ranked WHERE rn<=CAST((n+9)/10 AS INTEGER)),2
    UNION ALL SELECT 'top_decile_tie_break_deterministic',
           (SELECT CAST(customer AS INTEGER) FROM concentration_ranked WHERE rn=1),1
    UNION ALL SELECT 'sales_bridge_all_boundary_cases',
           (SELECT COUNT(*) FROM effects WHERE ABS(net_change-volume_effect-aov_effect-new_effect+credit_change)>.00001),0
    UNION ALL SELECT 'zero_sales_credit_only_bridge',
           (SELECT net_change FROM effects WHERE name='Credits only'),-400
    UNION ALL SELECT 'duplicates_primary_total_retained',
           (SELECT SUM(pence) FROM duplicate_ranked),400
    UNION ALL SELECT 'duplicate_sensitivity_removes_later_appearance_only',
           (SELECT SUM(pence) FROM duplicate_ranked WHERE appearance=1),300
    UNION ALL SELECT 'observed_zero_retention_not_missing',
           (SELECT active FROM month_grid WHERE cohort='2011-01' AND activity='2011-02'),0
    UNION ALL SELECT 'future_cohort_cell_absent',
           (SELECT COUNT(*) FROM month_grid WHERE cohort='2011-02' AND activity='2011-03'),0
    UNION ALL SELECT 'month_zero_retention_unity',
           (SELECT COUNT(*) FROM month_grid WHERE cohort=activity AND active<>cohort_size),0
    UNION ALL SELECT 'credit_ratio_zero_denominator_is_null',
           CASE WHEN 1.0*100/NULLIF(0,0) IS NULL THEN 1 ELSE 0 END,1
    UNION ALL SELECT 'line_invoice_net_reconciliation',
           (SELECT SUM(sales_pence-credit_pence) FROM invoices)-(SELECT SUM(amount_pence) FROM eligible),0
)
SELECT test_name,actual,expected
FROM checks
WHERE actual IS NULL OR ABS(actual-expected)>.00001
ORDER BY test_name;
