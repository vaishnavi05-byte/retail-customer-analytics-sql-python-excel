WITH monthly AS (
 SELECT month,SUM(sales_pence) AS sales_pence,SUM(credit_pence) AS credit_pence,
        SUM(sales_pence-credit_pence) AS net_pence
 FROM v_lines GROUP BY month
), lagged AS (
 SELECT *,LAG(net_pence) OVER(ORDER BY month) AS previous_net_pence FROM monthly
)
SELECT *,ROUND(1.0*(net_pence-previous_net_pence)/NULLIF(previous_net_pence,0),6) AS mom_net_growth,
       ROUND(1.0*credit_pence/NULLIF(sales_pence,0),6) AS credit_value_ratio
FROM lagged ORDER BY month;
