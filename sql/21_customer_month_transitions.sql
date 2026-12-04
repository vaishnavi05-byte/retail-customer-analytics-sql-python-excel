-- Decision: distinguish continued activity from observed reactivation.
-- A month is active if the customer has any positive-sale invoice.
-- Reactivation here means at least one entire calendar month without a positive
-- purchase between two active months. It is an observed transition, not recovered
-- revenue attributed to marketing. No before-source history is available.
WITH activity AS (
    SELECT customer_id,month,SUM(sales_pence) AS sales_pence,
           COUNT(*) AS sale_invoices
    FROM v_invoices WHERE customer_id IS NOT NULL AND sales_pence>0
    GROUP BY customer_id,month
), sequenced AS (
    SELECT *,LAG(month) OVER(PARTITION BY customer_id ORDER BY month) AS previous_active_month,
           ROW_NUMBER() OVER(PARTITION BY customer_id ORDER BY month) AS active_month_number
    FROM activity
), classified AS (
    SELECT *,CASE WHEN previous_active_month IS NULL THEN NULL ELSE
           (CAST(substr(month,1,4) AS INTEGER)-CAST(substr(previous_active_month,1,4) AS INTEGER))*12
           +CAST(substr(month,6,2) AS INTEGER)-CAST(substr(previous_active_month,6,2) AS INTEGER)
           END AS months_since_previous_activity
    FROM sequenced
), transitions AS (
    SELECT *,CASE WHEN active_month_number=1 THEN 'First observed active month'
                  WHEN months_since_previous_activity=1 THEN 'Active in consecutive months'
                  ELSE 'Active after at least one inactive month' END AS transition_group
    FROM classified
), summary AS (
    SELECT month,transition_group,COUNT(*) AS customers,
           SUM(sale_invoices) AS sale_invoices,SUM(sales_pence) AS sales_pence,
           AVG(1.0*months_since_previous_activity) AS mean_months_since_previous_activity
    FROM transitions GROUP BY month,transition_group
)
SELECT month,transition_group,customers,sale_invoices,sales_pence,
       ROUND(1.0*customers/SUM(customers) OVER(PARTITION BY month),6) AS active_customer_share,
       ROUND(1.0*sales_pence/SUM(sales_pence) OVER(PARTITION BY month),6) AS identified_sales_share,
       ROUND(1.0*sales_pence/customers,2) AS positive_sales_per_customer_pence,
       ROUND(mean_months_since_previous_activity,2) AS mean_months_since_previous_activity
FROM summary
ORDER BY month,transition_group;
