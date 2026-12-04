-- ROW_NUMBER produces exactly the top ceiling(10%) of customers, with stable ties.
WITH ranked AS (
 SELECT *,ROW_NUMBER() OVER(ORDER BY monetary_pence DESC,customer_id) AS rn,
        COUNT(*) OVER() AS n FROM v_customer_value
)
SELECT COUNT(*) AS customers,
       SUM(CASE WHEN rn<=CAST((n+9)/10 AS INTEGER) THEN 1 ELSE 0 END) AS top_decile_customers,
       SUM(CASE WHEN rn<=CAST((n+9)/10 AS INTEGER) THEN monetary_pence ELSE 0 END) AS top_decile_sales_pence,
       SUM(monetary_pence) AS identified_sales_pence,
       1.0*SUM(CASE WHEN rn<=CAST((n+9)/10 AS INTEGER) THEN monetary_pence ELSE 0 END)
       /SUM(monetary_pence) AS top_decile_share
FROM ranked;
