-- Full-build contracts return explicit counts, not a decorative pass flag.
-- Run after the source table and analytical views have been built.
-- NULL prerequisites are reported separately; they must not vanish inside SUM.
-- No business result reads this terminal audit output.
WITH invoice_conflicts AS (
    SELECT invoice_no,
           COUNT(DISTINCT COALESCE(customer_id,'MISSING')) AS customer_keys,
           COUNT(DISTINCT country) AS country_keys,
           COUNT(DISTINCT month) AS invoice_months
    FROM v_lines GROUP BY invoice_no
), customer_sales_direct AS (
    SELECT customer_id,SUM(amount_pence) AS sales_pence,
           COUNT(DISTINCT invoice_no) AS invoices,
           MIN(invoice_date) AS first_purchase,MAX(invoice_date) AS last_purchase
    FROM classified_lines
    WHERE classification='sale' AND customer_id IS NOT NULL
      AND invoice_date>='2010-12-01' AND invoice_date<'2011-12-01'
    GROUP BY customer_id
), invoice_sales_direct AS (
    SELECT invoice_no,SUM(amount_pence) AS signed_pence
    FROM classified_lines
    WHERE classification IN ('sale','credit')
      AND invoice_date>='2010-12-01' AND invoice_date<'2011-12-01'
    GROUP BY invoice_no
), customer_mismatches AS (
    SELECT d.customer_id
    FROM customer_sales_direct d LEFT JOIN v_customer_value c USING(customer_id)
    WHERE c.customer_id IS NULL OR c.monetary_pence<>d.sales_pence
       OR c.frequency<>d.invoices OR c.first_purchase<>d.first_purchase
       OR c.last_purchase<>d.last_purchase
), invoice_mismatches AS (
    SELECT d.invoice_no
    FROM invoice_sales_direct d LEFT JOIN v_invoices i USING(invoice_no)
    WHERE i.invoice_no IS NULL OR d.signed_pence<>i.net_pence
), contracts AS (
    SELECT 'source_expected_row_count' AS check_name,
           ABS(COUNT(*)-541909) AS violations,
           'Original UCI workbook has 541909 rows' AS expectation
    FROM classified_lines
    UNION ALL
    SELECT 'source_required_invoice',COUNT(*),'Invoice identifier is present'
    FROM classified_lines WHERE invoice_no IS NULL OR trim(invoice_no)=''
    UNION ALL
    SELECT 'source_required_stock_code',COUNT(*),'Stock code is present'
    FROM classified_lines WHERE stock_code IS NULL OR trim(stock_code)=''
    UNION ALL
    SELECT 'source_required_country',COUNT(*),'Recorded country is present'
    FROM classified_lines WHERE country IS NULL OR trim(country)=''
    UNION ALL
    SELECT 'source_datetime_parse',COUNT(*),'SQLite can parse all source timestamps'
    FROM classified_lines WHERE datetime(invoice_date) IS NULL
    UNION ALL
    SELECT 'source_money_integer',COUNT(*),'Prepared money uses integer pence'
    FROM classified_lines WHERE typeof(amount_pence)<>'integer'
    UNION ALL
    SELECT 'source_quantity_integer',COUNT(*),'Source quantities are integers'
    FROM classified_lines WHERE typeof(quantity)<>'integer'
    UNION ALL
    SELECT 'source_duplicate_flag_domain',COUNT(*),'Duplicate flag is 0 or 1'
    FROM classified_lines WHERE duplicate_flag NOT IN (0,1) OR duplicate_flag IS NULL
    UNION ALL
    SELECT 'source_classification_domain',COUNT(*),'All rows have one recognized classification'
    FROM classified_lines
    WHERE classification NOT IN ('sale','credit','non_merchandise','nonpositive_price',
                                 'zero_quantity','positive_cancellation','unmarked_negative')
       OR classification IS NULL
    UNION ALL
    SELECT 'sale_event_sign',COUNT(*),'Sales have positive quantity and price and non-C invoice'
    FROM classified_lines WHERE classification='sale'
      AND (quantity<=0 OR unit_price<=0 OR invoice_no LIKE 'C%')
    UNION ALL
    SELECT 'credit_event_sign',COUNT(*),'Credits have negative quantity, positive price and C invoice'
    FROM classified_lines WHERE classification='credit'
      AND (quantity>=0 OR unit_price<=0 OR invoice_no NOT LIKE 'C%')
    UNION ALL
    SELECT 'eligible_period_cutoff',COUNT(*),'No reporting event crosses the fixed bounds'
    FROM v_lines WHERE invoice_date<'2010-12-01' OR invoice_date>='2011-12-01'
    UNION ALL
    SELECT 'reporting_month_coverage',ABS(COUNT(DISTINCT month)-12),'Exactly twelve full months'
    FROM v_lines
    UNION ALL
    SELECT 'invoice_customer_consistency',COUNT(*),'One customer key including NULL per invoice'
    FROM invoice_conflicts WHERE customer_keys<>1
    UNION ALL
    SELECT 'invoice_country_consistency',COUNT(*),'One recorded country per invoice'
    FROM invoice_conflicts WHERE country_keys<>1
    UNION ALL
    SELECT 'invoice_month_consistency',COUNT(*),'One reporting month per invoice'
    FROM invoice_conflicts WHERE invoice_months<>1
    UNION ALL
    SELECT 'invoice_signed_money_reconciliation',COUNT(*),'Each invoice equals direct source-line sum'
    FROM invoice_mismatches
    UNION ALL
    SELECT 'customer_value_reconciliation',COUNT(*),'Customer frequency, dates and spend equal direct source aggregation'
    FROM customer_mismatches
    UNION ALL
    SELECT 'customer_population_extra_keys',COUNT(*),'No customer outside the direct positive-sale population'
    FROM v_customer_value c LEFT JOIN customer_sales_direct d USING(customer_id)
    WHERE d.customer_id IS NULL
    UNION ALL
    SELECT 'customer_null_key',COUNT(*),'Unknown IDs never become synthetic customers'
    FROM v_customer_value WHERE customer_id IS NULL OR customer_id=''
    UNION ALL
    SELECT 'customer_recency_nonnegative',COUNT(*),'Last purchase precedes the snapshot'
    FROM v_customer_value WHERE recency_days<1 OR recency_days IS NULL
    UNION ALL
    SELECT 'customer_first_last_order',COUNT(*),'First purchase is not after last purchase'
    FROM v_customer_value WHERE first_purchase>last_purchase
    UNION ALL
    SELECT 'customer_frequency_positive',COUNT(*),'Every included customer has at least one sale invoice'
    FROM v_customer_value WHERE frequency<1
    UNION ALL
    SELECT 'customer_monetary_nonnegative',COUNT(*),'Positive-sale customer spend is nonnegative'
    FROM v_customer_value WHERE monetary_pence<0
    UNION ALL
    SELECT 'anonymous_sales_preserved',ABS(
      (SELECT COALESCE(SUM(sales_pence),0) FROM v_lines WHERE customer_id IS NULL)-
      (SELECT COALESCE(SUM(amount_pence),0) FROM classified_lines
       WHERE classification='sale' AND customer_id IS NULL
         AND invoice_date>='2010-12-01' AND invoice_date<'2011-12-01')
    ),'Anonymous positive sales remain in reporting totals'
    UNION ALL
    SELECT 'credit_magnitude_preserved',ABS(
      (SELECT COALESCE(SUM(credit_pence),0) FROM v_lines)+
      (SELECT COALESCE(SUM(amount_pence),0) FROM classified_lines
       WHERE classification='credit' AND invoice_date>='2010-12-01' AND invoice_date<'2011-12-01')
    ),'Credit magnitudes equal the negative source credit sum'
)
SELECT check_name,violations,expectation
FROM contracts
ORDER BY check_name;
