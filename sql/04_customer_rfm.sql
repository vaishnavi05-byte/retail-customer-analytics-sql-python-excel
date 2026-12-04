-- Descriptive business rules, not a predictive churn model.
-- Percentile ranks keep tied values in the same score band.
WITH ranked AS (
 SELECT *,PERCENT_RANK() OVER(ORDER BY recency_days DESC) AS r_pct,
          PERCENT_RANK() OVER(ORDER BY frequency) AS f_pct,
          PERCENT_RANK() OVER(ORDER BY monetary_pence) AS m_pct
 FROM v_customer_value
), scored AS (
 SELECT *,MIN(5,1+CAST(r_pct*5 AS INTEGER)) AS r_score,
          MIN(5,1+CAST(f_pct*5 AS INTEGER)) AS f_score,
          MIN(5,1+CAST(m_pct*5 AS INTEGER)) AS m_score
 FROM ranked
)
SELECT customer_id,first_purchase,last_purchase,recency_days,frequency,monetary_pence,
       r_score,f_score,m_score,
       CASE WHEN recency_days>=90 AND m_pct>=0.75 THEN 'High value inactive'
            WHEN r_score>=4 AND f_score>=4 AND m_score>=4 THEN 'Champions'
            WHEN frequency=1 THEN 'One-time buyers'
            WHEN recency_days>=90 THEN 'Inactive'
            ELSE 'Active repeat buyers' END AS segment
FROM scored ORDER BY monetary_pence DESC,customer_id;
