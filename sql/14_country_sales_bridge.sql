-- Decision: explain net-sales change between the last two complete 3-month windows.
-- Baseline: Jun-Aug 2011. Comparison: Sep-Nov 2011. Each window has three months.
-- Exact bridge: delta net = invoice-count effect + average-invoice effect - delta credits.
-- Count effect uses BASE AOV; AOV effect uses CURRENT count, including their interaction.
-- For an absent base population, classify current sales as a new-country effect.
WITH countries AS (SELECT DISTINCT country FROM v_invoices),
periods AS (
    SELECT country,
           SUM(CASE WHEN month BETWEEN '2011-06' AND '2011-08' THEN sales_pence ELSE 0 END) AS base_sales,
           SUM(CASE WHEN month BETWEEN '2011-09' AND '2011-11' THEN sales_pence ELSE 0 END) AS current_sales,
           SUM(CASE WHEN month BETWEEN '2011-06' AND '2011-08' THEN credit_pence ELSE 0 END) AS base_credits,
           SUM(CASE WHEN month BETWEEN '2011-09' AND '2011-11' THEN credit_pence ELSE 0 END) AS current_credits,
           SUM(CASE WHEN month BETWEEN '2011-06' AND '2011-08' AND sales_pence>0 THEN 1 ELSE 0 END) AS base_invoices,
           SUM(CASE WHEN month BETWEEN '2011-09' AND '2011-11' AND sales_pence>0 THEN 1 ELSE 0 END) AS current_invoices
    FROM v_invoices GROUP BY country
), averages AS (
    SELECT *,1.0*base_sales/NULLIF(base_invoices,0) AS base_aov,
           1.0*current_sales/NULLIF(current_invoices,0) AS current_aov
    FROM periods
), effects AS (
    SELECT *,CASE WHEN base_invoices>0 THEN (current_invoices-base_invoices)*base_aov
                  ELSE 0 END AS invoice_count_effect,
           CASE WHEN base_invoices>0 AND current_invoices>0 THEN current_invoices*(current_aov-base_aov)
                ELSE 0 END AS average_invoice_effect,
           CASE WHEN base_invoices=0 THEN current_sales ELSE 0 END AS new_country_effect,
           current_credits-base_credits AS additional_credit_value,
           current_sales-current_credits-base_sales+base_credits AS net_change_pence
    FROM averages
)
SELECT country,base_sales,current_sales,base_credits,current_credits,
       base_invoices,current_invoices,ROUND(base_aov,2) AS base_average_invoice_pence,
       ROUND(current_aov,2) AS current_average_invoice_pence,
       ROUND(invoice_count_effect,2) AS invoice_count_effect_pence,
       ROUND(average_invoice_effect,2) AS average_invoice_effect_pence,
       new_country_effect AS new_country_effect_pence,additional_credit_value AS additional_credit_value_pence,
       net_change_pence,
       ROUND(net_change_pence-invoice_count_effect-average_invoice_effect-new_country_effect+additional_credit_value,6) AS bridge_residual_pence,
       CASE WHEN base_sales-base_credits=0 THEN NULL
            ELSE ROUND(1.0*net_change_pence/(base_sales-base_credits),6) END AS net_growth
FROM effects
ORDER BY net_change_pence DESC,country;
