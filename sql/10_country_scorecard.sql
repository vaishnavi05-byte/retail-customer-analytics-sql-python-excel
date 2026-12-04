-- Decision: prioritize country investigations using value AND denominator coverage.
-- Country is the recorded customer location, not a warehouse or shipment location.
-- Anonymous sales remain included. Cross-country customer counts are non-additive.
WITH country_invoices AS (
    SELECT country,
           SUM(sales_pence) AS sales_pence,
           SUM(credit_pence) AS credit_pence,
           SUM(net_pence) AS net_pence,
           SUM(CASE WHEN sales_pence>0 THEN 1 ELSE 0 END) AS sale_invoices,
           SUM(CASE WHEN credit_pence>0 THEN 1 ELSE 0 END) AS credit_invoices,
           COUNT(DISTINCT CASE WHEN sales_pence>0 THEN customer_id END) AS identified_customers,
           SUM(CASE WHEN customer_id IS NULL THEN sales_pence ELSE 0 END) AS anonymous_sales_pence
    FROM v_invoices
    GROUP BY country
), denominators AS (
    SELECT SUM(sales_pence) AS all_sales_pence,
           SUM(credit_pence) AS all_credit_pence,
           SUM(net_pence) AS all_net_pence
    FROM country_invoices
), rates AS (
    SELECT c.*,
           1.0*c.sales_pence/NULLIF(d.all_sales_pence,0) AS positive_sales_share,
           1.0*c.credit_pence/NULLIF(d.all_credit_pence,0) AS credit_value_share,
           1.0*c.net_pence/NULLIF(d.all_net_pence,0) AS net_sales_share,
           1.0*c.credit_pence/NULLIF(c.sales_pence,0) AS credit_value_ratio,
           1.0*c.sales_pence/NULLIF(c.sale_invoices,0) AS average_sale_invoice_pence,
           1.0*c.anonymous_sales_pence/NULLIF(c.sales_pence,0) AS anonymous_sales_share
    FROM country_invoices c CROSS JOIN denominators d
), ranked AS (
    SELECT *,DENSE_RANK() OVER(ORDER BY net_pence DESC) AS net_sales_rank,
           SUM(sales_pence) OVER(
               ORDER BY sales_pence DESC,country
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
           )*1.0/NULLIF(SUM(sales_pence) OVER(),0) AS cumulative_sales_share
    FROM rates
)
SELECT country,net_sales_rank,sales_pence,credit_pence,net_pence,
       sale_invoices,credit_invoices,identified_customers,
       ROUND(positive_sales_share,6) AS positive_sales_share,
       ROUND(credit_value_share,6) AS credit_value_share,
       ROUND(net_sales_share,6) AS net_sales_share,
       ROUND(credit_value_ratio,6) AS credit_value_ratio,
       ROUND(average_sale_invoice_pence,2) AS average_sale_invoice_pence,
       ROUND(anonymous_sales_share,6) AS anonymous_sales_share,
       ROUND(cumulative_sales_share,6) AS cumulative_sales_share,
       CASE WHEN sale_invoices<30 THEN 'Low invoice coverage'
            WHEN anonymous_sales_share>=0.20 THEN 'Review customer identification'
            WHEN credit_value_ratio>=0.05 THEN 'Review credit reasons'
            ELSE 'No rule triggered' END AS investigation_rule
FROM ranked
ORDER BY net_sales_rank,country;
