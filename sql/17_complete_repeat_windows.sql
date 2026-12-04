-- Decision: compare repeat outcomes using 30/60/90-day observation horizons.
-- Every horizon owns its own eligible population. Never compare their percentages
-- as if the denominators were identical. Same-day invoices are not repeat days.
-- The reporting end is exclusive: +horizon must be <= November 30, not December 1.
WITH horizons(days) AS (VALUES(30),(60),(90)),
first_dates AS (
    SELECT customer_id,date(first_purchase) AS first_purchase_date
    FROM v_customer_value
), next_day AS (
    SELECT f.customer_id,f.first_purchase_date,
           MIN(date(i.invoice_date)) AS next_purchase_date
    FROM first_dates f LEFT JOIN v_invoices i
      ON i.customer_id=f.customer_id AND i.sales_pence>0
     AND date(i.invoice_date)>f.first_purchase_date
    GROUP BY f.customer_id,f.first_purchase_date
), customer_windows AS (
    SELECT n.customer_id,n.first_purchase_date,n.next_purchase_date,h.days,
           date(n.first_purchase_date,'+'||h.days||' days') AS followup_end,
           CASE WHEN date(n.first_purchase_date,'+'||h.days||' days')<'2011-12-01'
                THEN 1 ELSE 0 END AS fully_observed,
           CASE WHEN n.next_purchase_date IS NOT NULL
                 AND n.next_purchase_date<=date(n.first_purchase_date,'+'||h.days||' days')
                THEN 1 ELSE 0 END AS repeated_in_window
    FROM next_day n CROSS JOIN horizons h
), summary AS (
    SELECT days,COUNT(*) AS observed_customers,
           SUM(fully_observed) AS eligible_customers,
           SUM(CASE WHEN fully_observed=0 THEN 1 ELSE 0 END) AS excluded_incomplete_customers,
           SUM(CASE WHEN fully_observed=1 THEN repeated_in_window ELSE 0 END) AS repeat_customers,
           MAX(CASE WHEN fully_observed=1 THEN first_purchase_date END) AS latest_eligible_first_date,
           SUM(CASE WHEN fully_observed=0 AND repeated_in_window=1 THEN 1 ELSE 0 END) AS censored_customers_already_repeated
    FROM customer_windows GROUP BY days
), common_population AS (
    -- A fair horizon-to-horizon comparison uses the same mature 90-day group.
    SELECT w.days,COUNT(*) AS common_90d_eligible_customers,
           SUM(w.repeated_in_window) AS common_population_repeats
    FROM customer_windows w
    WHERE date(w.first_purchase_date,'+90 days')<'2011-12-01'
    GROUP BY w.days
)
SELECT s.*,ROUND(1.0*s.repeat_customers/NULLIF(s.eligible_customers,0),6) AS eligible_repeat_rate,
       c.common_90d_eligible_customers,c.common_population_repeats,
       ROUND(1.0*c.common_population_repeats/NULLIF(c.common_90d_eligible_customers,0),6) AS common_population_repeat_rate
FROM summary s JOIN common_population c USING(days)
ORDER BY days;
