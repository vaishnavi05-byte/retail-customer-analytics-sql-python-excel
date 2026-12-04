-- Decision: propose product-pair merchandising hypotheses for a future experiment.
-- Use positive invoices with 2-20 DISTINCT eligible products. This bounds pair
-- explosion and deliberately excludes large wholesale-like baskets. Report the
-- excluded population; do not extrapolate lift to all transactions.
-- Presence, not quantity, defines each product's support. Product-pair ordering
-- ensures unordered pairs occur once per invoice and removes self-pairs.
WITH product_presence AS MATERIALIZED (
    SELECT DISTINCT invoice_no,stock_code
    FROM v_lines WHERE sales_pence>0
), basket_sizes AS (
    SELECT invoice_no,COUNT(*) AS products FROM product_presence GROUP BY invoice_no
), eligible_presence AS MATERIALIZED (
    SELECT p.invoice_no,p.stock_code
    FROM product_presence p JOIN basket_sizes b USING(invoice_no)
    WHERE b.products BETWEEN 2 AND 20
), basket_population AS (
    SELECT COUNT(*) AS eligible_baskets,
           SUM(products) AS eligible_product_presences
    FROM basket_sizes WHERE products BETWEEN 2 AND 20
), supports AS (
    SELECT stock_code,COUNT(*) AS product_baskets
    FROM eligible_presence GROUP BY stock_code
), pair_counts AS (
    SELECT a.stock_code AS product_a,b.stock_code AS product_b,
           COUNT(*) AS pair_baskets
    FROM eligible_presence a
    JOIN eligible_presence b ON a.invoice_no=b.invoice_no AND a.stock_code<b.stock_code
    GROUP BY a.stock_code,b.stock_code
    HAVING COUNT(*)>=20
), metrics AS (
    SELECT p.*,a.product_baskets AS baskets_a,b.product_baskets AS baskets_b,
           n.eligible_baskets,
           1.0*p.pair_baskets/NULLIF(n.eligible_baskets,0) AS pair_support,
           1.0*p.pair_baskets/a.product_baskets AS confidence_a_to_b,
           1.0*p.pair_baskets/b.product_baskets AS confidence_b_to_a,
           1.0*p.pair_baskets*n.eligible_baskets/(a.product_baskets*b.product_baskets) AS lift
    FROM pair_counts p JOIN supports a ON a.stock_code=p.product_a
    JOIN supports b ON b.stock_code=p.product_b CROSS JOIN basket_population n
)
SELECT product_a,product_b,pair_baskets,baskets_a,baskets_b,eligible_baskets,
       ROUND(pair_support,6) AS pair_support,
       ROUND(confidence_a_to_b,6) AS confidence_a_to_b,
       ROUND(confidence_b_to_a,6) AS confidence_b_to_a,
       ROUND(lift,4) AS lift,
       (SELECT COUNT(*) FROM basket_sizes WHERE products=1) AS excluded_single_product_baskets,
       (SELECT COUNT(*) FROM basket_sizes WHERE products>20) AS excluded_large_baskets
FROM metrics
ORDER BY lift DESC,pair_baskets DESC,product_a,product_b
LIMIT 100;
