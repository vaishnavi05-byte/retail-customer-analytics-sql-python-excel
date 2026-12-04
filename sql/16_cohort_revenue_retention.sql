-- Decision: compare customer-count retention with positive-sales retention.
-- Uses first OBSERVED purchase cohorts. Only identified positive-purchase customers
-- enter the cohort denominator. A repeat buyer can spend more than in month zero,
-- so revenue retention may exceed 100%. This is neither profit nor net retention.
-- Credits remain a separate customer-linked event-period measure, not matched refunds.
WITH customer_cohorts AS (
    SELECT customer_id,substr(first_purchase,1,7) AS cohort_month
    FROM v_customer_value
), cohort_sizes AS (
    SELECT cohort_month,COUNT(*) AS cohort_customers
    FROM customer_cohorts GROUP BY cohort_month
), observed_months AS (
    SELECT DISTINCT month FROM v_lines
), cohort_grid AS (
    SELECT c.cohort_month,c.cohort_customers,m.month AS activity_month,
           (CAST(substr(m.month,1,4) AS INTEGER)-CAST(substr(c.cohort_month,1,4) AS INTEGER))*12
           +CAST(substr(m.month,6,2) AS INTEGER)-CAST(substr(c.cohort_month,6,2) AS INTEGER) AS month_age
    FROM cohort_sizes c CROSS JOIN observed_months m
    WHERE m.month>=c.cohort_month
), cohort_events AS (
    SELECT c.cohort_month,i.month AS activity_month,
           COUNT(DISTINCT CASE WHEN i.sales_pence>0 THEN i.customer_id END) AS active_customers,
           SUM(i.sales_pence) AS sales_pence,SUM(i.credit_pence) AS credit_pence,
           SUM(CASE WHEN i.sales_pence>0 THEN 1 ELSE 0 END) AS sale_invoices
    FROM customer_cohorts c JOIN v_invoices i ON i.customer_id=c.customer_id
    WHERE i.month>=c.cohort_month
    GROUP BY c.cohort_month,i.month
), complete_cells AS (
    SELECT g.*,COALESCE(e.active_customers,0) AS active_customers,
           COALESCE(e.sales_pence,0) AS sales_pence,
           COALESCE(e.credit_pence,0) AS credit_pence,
           COALESCE(e.sale_invoices,0) AS sale_invoices
    FROM cohort_grid g LEFT JOIN cohort_events e
      ON e.cohort_month=g.cohort_month AND e.activity_month=g.activity_month
), baselines AS (
    SELECT *,MAX(CASE WHEN month_age=0 THEN sales_pence END)
             OVER(PARTITION BY cohort_month) AS month_zero_sales_pence
    FROM complete_cells
)
SELECT cohort_month,activity_month,month_age,cohort_customers,active_customers,
       sale_invoices,sales_pence,credit_pence,month_zero_sales_pence,
       ROUND(1.0*active_customers/cohort_customers,6) AS customer_retention,
       ROUND(1.0*sales_pence/NULLIF(month_zero_sales_pence,0),6) AS positive_revenue_retention,
       ROUND(1.0*sales_pence/NULLIF(active_customers,0),2) AS sales_per_active_customer_pence,
       ROUND(1.0*sales_pence/cohort_customers,2) AS sales_per_original_customer_pence,
       ROUND(1.0*credit_pence/NULLIF(sales_pence,0),6) AS credit_value_ratio
FROM baselines
ORDER BY cohort_month,month_age;
