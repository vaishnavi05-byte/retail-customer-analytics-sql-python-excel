-- Decision: describe purchasing timing without inventing store opening hours.
-- Normalize weekday totals by calendar weekday opportunities, not just active days.
-- Hour is the raw source timestamp hour, not the customer's local timezone.
-- This query returns seven weekday rows plus 24 hour rows with explicit scope.
WITH RECURSIVE calendar(day) AS (
    SELECT date('2010-12-01')
    UNION ALL SELECT date(day,'+1 day') FROM calendar WHERE day<'2011-11-30'
), hours(hour) AS (
    SELECT 0 UNION ALL SELECT hour+1 FROM hours WHERE hour<23
), weekday_opportunities AS (
    SELECT CAST(strftime('%w',day) AS INTEGER) AS weekday,COUNT(*) AS calendar_days
    FROM calendar GROUP BY strftime('%w',day)
), weekday_events AS (
    SELECT CAST(strftime('%w',invoice_date) AS INTEGER) AS weekday,
           SUM(sales_pence) AS sales_pence,SUM(credit_pence) AS credit_pence,
           SUM(CASE WHEN sales_pence>0 THEN 1 ELSE 0 END) AS sale_invoices,
           COUNT(DISTINCT CASE WHEN sales_pence>0 THEN date(invoice_date) END) AS active_sale_dates
    FROM v_invoices GROUP BY strftime('%w',invoice_date)
), weekday_result AS (
    SELECT 'weekday' AS grain,o.weekday AS sort_key,
           CASE o.weekday WHEN 0 THEN 'Sunday' WHEN 1 THEN 'Monday' WHEN 2 THEN 'Tuesday'
                          WHEN 3 THEN 'Wednesday' WHEN 4 THEN 'Thursday' WHEN 5 THEN 'Friday'
                          WHEN 6 THEN 'Saturday' END AS label,
           COALESCE(e.sales_pence,0) AS sales_pence,COALESCE(e.credit_pence,0) AS credit_pence,
           COALESCE(e.sale_invoices,0) AS sale_invoices,
           COALESCE(e.active_sale_dates,0) AS active_sale_dates,o.calendar_days,
           ROUND(1.0*COALESCE(e.sales_pence,0)/o.calendar_days,2) AS sales_per_calendar_day_pence
    FROM weekday_opportunities o LEFT JOIN weekday_events e USING(weekday)
), hour_events AS (
    SELECT CAST(strftime('%H',invoice_date) AS INTEGER) AS hour,
           SUM(sales_pence) AS sales_pence,SUM(credit_pence) AS credit_pence,
           SUM(CASE WHEN sales_pence>0 THEN 1 ELSE 0 END) AS sale_invoices,
           COUNT(DISTINCT CASE WHEN sales_pence>0 THEN date(invoice_date) END) AS active_sale_dates
    FROM v_invoices GROUP BY strftime('%H',invoice_date)
), hour_result AS (
    SELECT 'hour' AS grain,h.hour AS sort_key,printf('%02d:00',h.hour) AS label,
           COALESCE(e.sales_pence,0) AS sales_pence,COALESCE(e.credit_pence,0) AS credit_pence,
           COALESCE(e.sale_invoices,0) AS sale_invoices,
           COALESCE(e.active_sale_dates,0) AS active_sale_dates,
           (SELECT COUNT(*) FROM calendar) AS calendar_days,
           ROUND(1.0*COALESCE(e.sales_pence,0)/(SELECT COUNT(*) FROM calendar),2) AS sales_per_calendar_day_pence
    FROM hours h LEFT JOIN hour_events e USING(hour)
)
SELECT * FROM weekday_result
UNION ALL SELECT * FROM hour_result
ORDER BY grain,sort_key;
