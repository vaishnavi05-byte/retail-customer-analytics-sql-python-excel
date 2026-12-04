-- Only customers with a complete 90-calendar-day follow-up window.
-- Repeat means a different positive invoice on days 1..90, not a same-day split.
WITH eligible AS (
 SELECT * FROM v_customer_value WHERE date(first_purchase)<=date('2011-12-01','-91 days')
), flags AS (
 SELECT e.customer_id,e.first_purchase,
        MAX(CASE WHEN date(i.invoice_date)>date(e.first_purchase)
                  AND date(i.invoice_date)<=date(e.first_purchase,'+90 days')
                 THEN 1 ELSE 0 END) AS repeated_90d
 FROM eligible e LEFT JOIN v_invoices i ON i.customer_id=e.customer_id AND i.sales_pence>0
 GROUP BY e.customer_id,e.first_purchase
)
SELECT substr(first_purchase,1,7) AS first_purchase_month,COUNT(*) AS eligible_customers,
       SUM(repeated_90d) AS repeat_customers,
       ROUND(1.0*SUM(repeated_90d)/COUNT(*),6) AS repeat_rate_90d
FROM flags GROUP BY substr(first_purchase,1,7) ORDER BY first_purchase_month;
