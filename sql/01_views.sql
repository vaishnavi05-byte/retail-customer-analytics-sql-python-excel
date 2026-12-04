-- Locked historical reporting period: twelve complete months.
-- The last source month (December 2011) is incomplete and is excluded.
CREATE VIEW v_lines AS
SELECT *, substr(invoice_date,1,7) AS month,
       CASE WHEN classification='sale' THEN amount_pence ELSE 0 END AS sales_pence,
       CASE WHEN classification='credit' THEN -amount_pence ELSE 0 END AS credit_pence
FROM classified_lines
WHERE classification IN ('sale','credit')
  AND invoice_date >= '2010-12-01' AND invoice_date < '2011-12-01';

-- Aggregate to invoice grain BEFORE customer joins: prevents line-item fan-out.
CREATE VIEW v_invoices AS
SELECT invoice_no, MIN(invoice_date) AS invoice_date, MAX(invoice_date) AS invoice_end_timestamp,
       MIN(customer_id) AS customer_id,
       MIN(country) AS country, MIN(month) AS month,
       SUM(sales_pence) AS sales_pence, SUM(credit_pence) AS credit_pence,
       SUM(sales_pence-credit_pence) AS net_pence,
       COUNT(*) AS line_count
FROM v_lines GROUP BY invoice_no;

CREATE VIEW v_customer_value AS
SELECT customer_id, MIN(invoice_date) AS first_purchase,
       MAX(invoice_end_timestamp) AS last_purchase,
       CAST(julianday('2011-12-01')-julianday(date(MAX(invoice_end_timestamp))) AS INTEGER) AS recency_days,
       COUNT(*) AS frequency, SUM(sales_pence) AS monetary_pence
FROM v_invoices WHERE customer_id IS NOT NULL AND sales_pence>0
GROUP BY customer_id;
