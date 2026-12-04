-- Run independently after refresh. Differences should equal zero.
SELECT 'invoice_to_line_net_pence' AS check_name,
 (SELECT SUM(net_pence) FROM v_invoices)-(SELECT SUM(sales_pence-credit_pence) FROM v_lines) AS difference
UNION ALL
SELECT 'identified_customer_sales_pence',
 (SELECT SUM(monetary_pence) FROM v_customer_value)-
 (SELECT SUM(sales_pence) FROM v_lines WHERE customer_id IS NOT NULL)
UNION ALL
SELECT 'invoice_multi_customer_or_country',COUNT(*) FROM (
 SELECT invoice_no FROM v_lines GROUP BY invoice_no
 HAVING COUNT(DISTINCT COALESCE(customer_id,'MISSING'))>1 OR COUNT(DISTINCT country)>1
);
