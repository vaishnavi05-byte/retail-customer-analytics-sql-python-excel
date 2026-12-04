-- Decision: compare historical positive sales and credit-note exposure per customer.
-- All known-ID invoice customers are included, even when they only have credits.
-- Credits are not assigned to an original invoice. A negative event-period balance
-- therefore does not establish a loss-making customer or a valid fraud signal.
WITH customers AS (
    SELECT customer_id,MIN(invoice_date) AS first_event,MAX(invoice_date) AS last_event,
           SUM(sales_pence) AS positive_sales_pence,SUM(credit_pence) AS credit_value_pence,
           SUM(net_pence) AS net_event_value_pence,
           SUM(CASE WHEN sales_pence>0 THEN 1 ELSE 0 END) AS sale_invoices,
           SUM(CASE WHEN credit_pence>0 THEN 1 ELSE 0 END) AS credit_invoices,
           COUNT(DISTINCT country) AS observed_countries
    FROM v_invoices WHERE customer_id IS NOT NULL GROUP BY customer_id
), coverage_bands AS (
    SELECT *,CASE WHEN sale_invoices=0 THEN 'Credit-only observed customer'
                  WHEN sale_invoices<5 THEN 'Fewer than 5 sale invoices'
                  ELSE 'At least 5 sale invoices' END AS coverage_band,
           CASE WHEN positive_sales_pence=0 THEN NULL
                ELSE 1.0*credit_value_pence/positive_sales_pence END AS credit_value_ratio
    FROM customers
), ranked AS (
    SELECT *,DENSE_RANK() OVER(ORDER BY credit_value_pence DESC) AS credit_value_rank,
           SUM(credit_value_pence) OVER(
               ORDER BY credit_value_pence DESC,customer_id ROWS UNBOUNDED PRECEDING
           )*1.0/NULLIF(SUM(credit_value_pence) OVER(),0) AS cumulative_known_customer_credit_share
    FROM coverage_bands
)
SELECT customer_id,first_event,last_event,positive_sales_pence,credit_value_pence,
       net_event_value_pence,sale_invoices,credit_invoices,observed_countries,coverage_band,
       ROUND(credit_value_ratio,6) AS credit_value_ratio,credit_value_rank,
       ROUND(cumulative_known_customer_credit_share,6) AS cumulative_known_customer_credit_share,
       CASE WHEN sale_invoices=0 THEN 'Review unmatched observed purchase history'
            WHEN sale_invoices<5 THEN 'Low sale-invoice coverage'
            WHEN credit_value_ratio>=0.20 AND credit_value_pence>=100000
                 THEN 'Review credit reasons and original invoices'
            ELSE 'No rule triggered' END AS investigation_rule
FROM ranked
ORDER BY credit_value_rank,customer_id;
