-- Decision: expose source coverage before presenting business measures.
-- All source dates, including partial December 2011, remain in this profile.
-- Quality categories overlap intentionally; they must not be summed as disjoint rows.
-- The separate classification audit is mutually exclusive.
WITH source_months AS (
    SELECT substr(invoice_date,1,7) AS month,
           COUNT(*) AS source_rows,
           COUNT(DISTINCT invoice_no) AS source_invoices,
           COUNT(DISTINCT customer_id) AS known_customers,
           SUM(CASE WHEN customer_id IS NULL THEN 1 ELSE 0 END) AS missing_customer_rows,
           SUM(CASE WHEN description='' THEN 1 ELSE 0 END) AS blank_description_rows,
           SUM(duplicate_flag) AS exact_repeated_appearances,
           SUM(CASE WHEN unit_price<=0 THEN 1 ELSE 0 END) AS nonpositive_price_rows,
           SUM(CASE WHEN quantity<0 THEN 1 ELSE 0 END) AS negative_quantity_rows,
           SUM(CASE WHEN classification IN ('sale','credit') THEN 1 ELSE 0 END) AS eligible_merchandise_rows,
           SUM(CASE WHEN classification='sale' THEN amount_pence ELSE 0 END) AS eligible_sales_pence,
           SUM(CASE WHEN classification='sale' AND customer_id IS NULL THEN amount_pence ELSE 0 END) AS unknown_customer_sales_pence,
           SUM(CASE WHEN classification='sale' AND duplicate_flag=1 THEN amount_pence ELSE 0 END) AS repeated_positive_pence,
           MIN(invoice_date) AS first_timestamp,MAX(invoice_date) AS last_timestamp
    FROM classified_lines GROUP BY substr(invoice_date,1,7)
), invoice_keys AS (
    SELECT invoice_no,COUNT(DISTINCT COALESCE(customer_id,'MISSING')) AS customer_keys,
           COUNT(DISTINCT country) AS country_keys,COUNT(DISTINCT substr(invoice_date,1,7)) AS months
    FROM classified_lines GROUP BY invoice_no
), source_contracts AS (
    SELECT SUM(CASE WHEN customer_keys>1 THEN 1 ELSE 0 END) AS invoices_with_multiple_customer_keys,
           SUM(CASE WHEN country_keys>1 THEN 1 ELSE 0 END) AS invoices_with_multiple_countries,
           SUM(CASE WHEN months>1 THEN 1 ELSE 0 END) AS invoices_spanning_months
    FROM invoice_keys
)
SELECT s.*,ROUND(1.0*missing_customer_rows/source_rows,6) AS missing_customer_row_share,
       ROUND(1.0*blank_description_rows/source_rows,6) AS blank_description_row_share,
       ROUND(1.0*exact_repeated_appearances/source_rows,6) AS repeated_row_share,
       ROUND(1.0*eligible_merchandise_rows/source_rows,6) AS eligible_row_share,
       ROUND(1.0*unknown_customer_sales_pence/NULLIF(eligible_sales_pence,0),6) AS unknown_customer_sales_share,
       ROUND(1.0*repeated_positive_pence/NULLIF(eligible_sales_pence,0),6) AS repeated_positive_sales_share,
       CASE WHEN month='2011-12' THEN 'Partial source month; excluded from reporting'
            ELSE 'Included complete reporting month' END AS reporting_scope,
       c.invoices_with_multiple_customer_keys,c.invoices_with_multiple_countries,c.invoices_spanning_months
FROM source_months s CROSS JOIN source_contracts c
ORDER BY month;
