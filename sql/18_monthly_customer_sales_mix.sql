-- Decision: distinguish sales from newly observed versus previously observed buyers.
-- This is observed-history accounting, not acquisition-channel attribution.
-- Unknown IDs and credits without an observed positive purchase remain explicit.
-- Mutually exclusive groups reconcile to all invoice sales and credit totals.
WITH customer_history AS (
    SELECT customer_id,substr(first_purchase,1,7) AS first_month
    FROM v_customer_value
), classified_invoices AS (
    SELECT i.invoice_no,i.month,i.customer_id,i.sales_pence,i.credit_pence,
           CASE WHEN i.customer_id IS NULL THEN 'Unknown customer'
                WHEN c.first_month IS NULL OR i.month<c.first_month THEN 'No earlier observed purchase'
                WHEN i.month=c.first_month THEN 'First observed month'
                ELSE 'Previously observed customer' END AS customer_history_group
    FROM v_invoices i LEFT JOIN customer_history c USING(customer_id)
), grouped AS (
    SELECT month,customer_history_group,
           SUM(sales_pence) AS sales_pence,SUM(credit_pence) AS credit_pence,
           SUM(sales_pence-credit_pence) AS net_pence,
           SUM(CASE WHEN sales_pence>0 THEN 1 ELSE 0 END) AS sale_invoices,
           COUNT(DISTINCT CASE WHEN sales_pence>0 THEN customer_id END) AS positive_customers
    FROM classified_invoices GROUP BY month,customer_history_group
), shares AS (
    SELECT *,SUM(sales_pence) OVER(PARTITION BY month) AS month_sales_pence,
           SUM(credit_pence) OVER(PARTITION BY month) AS month_credit_pence
    FROM grouped
)
SELECT month,customer_history_group,sales_pence,credit_pence,net_pence,sale_invoices,positive_customers,
       ROUND(1.0*sales_pence/NULLIF(month_sales_pence,0),6) AS positive_sales_share,
       ROUND(1.0*credit_pence/NULLIF(month_credit_pence,0),6) AS credit_value_share,
       ROUND(1.0*sales_pence/NULLIF(sale_invoices,0),2) AS average_sale_invoice_pence
FROM shares
ORDER BY month,customer_history_group;
