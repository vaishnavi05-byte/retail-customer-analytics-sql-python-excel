-- Reusable Excel input. Credit value is an event-period ratio, not matched returns.
SELECT month,country,
       SUM(sales_pence) AS sales_pence,
       SUM(credit_pence) AS credit_pence,
       SUM(net_pence) AS net_pence,
       SUM(CASE WHEN sales_pence>0 THEN 1 ELSE 0 END) AS sale_invoices,
       SUM(CASE WHEN credit_pence>0 THEN 1 ELSE 0 END) AS credit_invoices
FROM v_invoices GROUP BY month,country ORDER BY month,country;
