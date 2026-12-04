-- Decision: describe observed buying cadence before setting contact timing.
-- Several invoices on one date form one purchase day for this analysis.
-- An interval is observed only after a second purchase day; this is not survival
-- estimation. Customers with no observed repeat have no measured interval.
WITH purchase_days AS (
    SELECT DISTINCT customer_id,date(invoice_date) AS purchase_date
    FROM v_invoices
    WHERE customer_id IS NOT NULL AND sales_pence>0
), sequenced AS (
    SELECT customer_id,purchase_date,
           LAG(purchase_date) OVER(
               PARTITION BY customer_id ORDER BY purchase_date
           ) AS previous_purchase_date,
           ROW_NUMBER() OVER(
               PARTITION BY customer_id ORDER BY purchase_date
           ) AS purchase_day_number
    FROM purchase_days
), gaps AS (
    SELECT customer_id,purchase_date,previous_purchase_date,purchase_day_number,
           CAST(julianday(purchase_date)-julianday(previous_purchase_date) AS INTEGER) AS gap_days
    FROM sequenced
    WHERE previous_purchase_date IS NOT NULL
), banded AS (
    SELECT *,CASE WHEN gap_days<=7 THEN '01. 1-7 days'
                  WHEN gap_days<=30 THEN '02. 8-30 days'
                  WHEN gap_days<=60 THEN '03. 31-60 days'
                  WHEN gap_days<=90 THEN '04. 61-90 days'
                  ELSE '05. Over 90 days' END AS interval_band
    FROM gaps
), ranked_intervals AS (
    SELECT *,ROW_NUMBER() OVER(ORDER BY gap_days,customer_id,purchase_date) AS gap_rank,
           COUNT(*) OVER() AS n
    FROM banded
), median AS (
    -- For odd n both bounds select the same record; even n selects two records.
    SELECT AVG(1.0*gap_days) AS median_observed_gap_days
    FROM ranked_intervals
    WHERE gap_rank IN (CAST((n+1)/2 AS INTEGER),CAST((n+2)/2 AS INTEGER))
), summary AS (
    SELECT interval_band,COUNT(*) AS observed_intervals,
           COUNT(DISTINCT customer_id) AS customers_with_interval,
           SUM(CASE WHEN purchase_day_number=2 THEN 1 ELSE 0 END) AS first_repeat_intervals,
           MIN(gap_days) AS min_gap_days,MAX(gap_days) AS max_gap_days,
           ROUND(AVG(1.0*gap_days),2) AS mean_gap_days
    FROM banded
    GROUP BY interval_band
)
SELECT s.*,ROUND(1.0*observed_intervals/SUM(observed_intervals) OVER(),6) AS interval_share,
       m.median_observed_gap_days,
       (SELECT COUNT(*) FROM v_customer_value WHERE frequency=1) AS single_invoice_customers
FROM summary s CROSS JOIN median m
ORDER BY interval_band;
