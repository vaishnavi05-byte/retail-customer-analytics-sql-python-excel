-- Rank only products with >= GBP 1,000 sales and >= 10 sale invoices.
-- Filters avoid drawing conclusions from tiny denominators.
WITH products AS (
 SELECT stock_code,MAX(description) AS example_description,
        SUM(sales_pence) AS sales_pence,SUM(credit_pence) AS credit_pence,
        COUNT(DISTINCT CASE WHEN sales_pence>0 THEN invoice_no END) AS sale_invoices
 FROM v_lines GROUP BY stock_code
), eligible AS (
 SELECT *,1.0*credit_pence/sales_pence AS credit_value_ratio FROM products
 WHERE sales_pence>=100000 AND sale_invoices>=10
)
SELECT *,DENSE_RANK() OVER(ORDER BY credit_value_ratio DESC) AS credit_rank,
       SUM(credit_pence) OVER(ORDER BY credit_pence DESC,stock_code ROWS UNBOUNDED PRECEDING)*1.0
       /NULLIF(SUM(credit_pence) OVER(),0) AS cumulative_credit_share
FROM eligible ORDER BY credit_value_ratio DESC,stock_code;
