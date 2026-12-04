-- Decision: identify dates needing invoice review, without claiming statistical
-- significance. This is a transparent magnitude/coverage rule, not an anomaly model.
-- Calendar dates with no events remain zero. A current day cannot enter its own
-- trailing comparison window. Raw timestamps have no supplied timezone.
WITH RECURSIVE calendar(day) AS (
    SELECT date('2010-12-01')
    UNION ALL
    SELECT date(day,'+1 day') FROM calendar WHERE day<date('2011-11-30')
), daily_events AS (
    SELECT date(invoice_date) AS day,
           SUM(sales_pence) AS sales_pence,SUM(credit_pence) AS credit_pence,
           SUM(CASE WHEN sales_pence>0 THEN 1 ELSE 0 END) AS sale_invoices,
           MAX(sales_pence) AS largest_positive_invoice_pence
    FROM v_invoices
    GROUP BY date(invoice_date)
), complete_days AS (
    SELECT c.day,COALESCE(d.sales_pence,0) AS sales_pence,
           COALESCE(d.credit_pence,0) AS credit_pence,
           COALESCE(d.sale_invoices,0) AS sale_invoices,
           COALESCE(d.largest_positive_invoice_pence,0) AS largest_positive_invoice_pence
    FROM calendar c LEFT JOIN daily_events d ON d.day=c.day
), rolling AS (
    SELECT *,COUNT(*) OVER(
               ORDER BY day ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING
           ) AS prior_calendar_days,
           AVG(1.0*sales_pence) OVER(
               ORDER BY day ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING
           ) AS prior_28d_mean_sales_pence,
           AVG(1.0*credit_pence) OVER(
               ORDER BY day ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING
           ) AS prior_28d_mean_credit_pence,
           SUM(sales_pence-credit_pence) OVER(
               ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
           ) AS trailing_7d_net_pence
    FROM complete_days
)
SELECT day,sales_pence,credit_pence,sales_pence-credit_pence AS net_pence,
       sale_invoices,largest_positive_invoice_pence,trailing_7d_net_pence,
       prior_calendar_days,ROUND(prior_28d_mean_sales_pence,2) AS prior_28d_mean_sales_pence,
       ROUND(prior_28d_mean_credit_pence,2) AS prior_28d_mean_credit_pence,
       ROUND(1.0*sales_pence/NULLIF(prior_28d_mean_sales_pence,0),4) AS sales_to_prior_mean,
       ROUND(1.0*largest_positive_invoice_pence/NULLIF(sales_pence,0),4) AS largest_invoice_sales_share,
       CASE WHEN prior_calendar_days<28 THEN 'Insufficient prior calendar history'
            WHEN sales_pence>3*prior_28d_mean_sales_pence AND sale_invoices>=10
                 THEN 'Sales above 3x trailing mean'
            WHEN credit_pence>5*prior_28d_mean_credit_pence AND credit_pence>=100000
                 THEN 'Credits above 5x trailing mean and GBP 1000'
            ELSE 'No rule triggered' END AS review_reason
FROM rolling
ORDER BY day;
