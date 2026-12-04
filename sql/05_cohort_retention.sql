-- First OBSERVED purchase month; not proven customer acquisition.
-- Future months are absent (blank in the matrix), not zero retention.
WITH firsts AS (
 SELECT customer_id,substr(first_purchase,1,7) AS cohort_month FROM v_customer_value
), sizes AS (
 SELECT cohort_month,COUNT(*) AS cohort_size FROM firsts GROUP BY cohort_month
), activity AS (
 SELECT DISTINCT customer_id,month FROM v_invoices
 WHERE customer_id IS NOT NULL AND sales_pence>0
), calendar AS (SELECT DISTINCT month FROM v_lines), cells AS (
 SELECT s.cohort_month,s.cohort_size,c.month AS activity_month,
        (CAST(substr(c.month,1,4) AS INTEGER)-CAST(substr(s.cohort_month,1,4) AS INTEGER))*12
        +CAST(substr(c.month,6,2) AS INTEGER)-CAST(substr(s.cohort_month,6,2) AS INTEGER) AS month_age
 FROM sizes s CROSS JOIN calendar c WHERE c.month>=s.cohort_month
)
SELECT c.cohort_month,c.activity_month,c.month_age,c.cohort_size,
       COUNT(DISTINCT a.customer_id) AS active_customers,
       ROUND(1.0*COUNT(DISTINCT a.customer_id)/c.cohort_size,6) AS retention
FROM cells c LEFT JOIN firsts f ON f.cohort_month=c.cohort_month
LEFT JOIN activity a ON a.customer_id=f.customer_id AND a.month=c.activity_month
GROUP BY c.cohort_month,c.activity_month,c.month_age,c.cohort_size
ORDER BY c.cohort_month,c.month_age;
