-- Decision: describe concentration at country and customer grain separately.
-- Both use positive eligible sales; negative event-period balances would invalidate
-- the nonnegative assumptions of Lorenz/Gini calculations.
-- Country HHI uses share fractions, ranges 1/n..1, and is not a competition-law
-- conclusion. Customer Gini describes observed spend, not wealth or profitability.
WITH country_sales AS (
    SELECT country,SUM(sales_pence) AS sales_pence
    FROM v_invoices GROUP BY country HAVING SUM(sales_pence)>0
), country_shares AS (
    SELECT *,1.0*sales_pence/SUM(sales_pence) OVER() AS share
    FROM country_sales
), country_ranked AS (
    SELECT *,ROW_NUMBER() OVER(ORDER BY sales_pence DESC,country) AS rn
    FROM country_shares
), customer_ordered AS (
    SELECT customer_id,monetary_pence,
           ROW_NUMBER() OVER(ORDER BY monetary_pence,customer_id) AS ascending_rank,
           ROW_NUMBER() OVER(ORDER BY monetary_pence DESC,customer_id) AS descending_rank,
           COUNT(*) OVER() AS n,
           SUM(monetary_pence) OVER() AS total_sales,
           SUM(monetary_pence) OVER(
               ORDER BY monetary_pence,customer_id ROWS UNBOUNDED PRECEDING
           ) AS cumulative_sales_pence
    FROM v_customer_value
), customer_stats AS (
    SELECT COUNT(*) AS customers,MAX(total_sales) AS identified_sales_pence,
           2.0*SUM(ascending_rank*monetary_pence)/(MAX(n)*MAX(total_sales))
               -(MAX(n)+1.0)/MAX(n) AS observed_spend_gini,
           SUM(CASE WHEN descending_rank<=CAST((n+9)/10 AS INTEGER) THEN monetary_pence ELSE 0 END)*1.0
               /MAX(total_sales) AS top_decile_share,
           SUM(CASE WHEN descending_rank<=CAST((n+99)/100 AS INTEGER) THEN monetary_pence ELSE 0 END)*1.0
               /MAX(total_sales) AS top_one_percent_share,
           SUM(CASE WHEN ascending_rank<=CAST(n/2 AS INTEGER) THEN monetary_pence ELSE 0 END)*1.0
               /MAX(total_sales) AS lower_half_sales_share
    FROM customer_ordered
), country_stats AS (
    SELECT COUNT(*) AS countries,SUM(sales_pence) AS all_country_sales_pence,
           SUM(share*share) AS country_hhi,
           SUM(CASE WHEN rn<=1 THEN share ELSE 0 END) AS largest_country_share,
           SUM(CASE WHEN rn<=3 THEN share ELSE 0 END) AS top_three_country_share,
           SUM(CASE WHEN rn<=5 THEN share ELSE 0 END) AS top_five_country_share
    FROM country_ranked
)
SELECT c.countries,c.all_country_sales_pence,ROUND(c.country_hhi,6) AS country_hhi,
       ROUND(1.0/NULLIF(c.country_hhi,0),3) AS effective_equal_sized_countries,
       ROUND(c.largest_country_share,6) AS largest_country_share,
       ROUND(c.top_three_country_share,6) AS top_three_country_share,
       ROUND(c.top_five_country_share,6) AS top_five_country_share,
       s.customers,s.identified_sales_pence,
       ROUND(s.observed_spend_gini,6) AS observed_customer_spend_gini,
       ROUND(s.top_decile_share,6) AS top_decile_share,
       ROUND(s.top_one_percent_share,6) AS top_one_percent_share,
       ROUND(s.lower_half_sales_share,6) AS lower_half_sales_share
FROM country_stats c CROSS JOIN customer_stats s;
