# SQL catalog

SQL owns the analytical queries. Python downloads and prepares the source, loads SQLite, executes SQL, and independently reconciles the results. The workbook consumes their exports. SQL source is not mixed with dashboard code.

All queries use SQLite 3.35+ syntax. Reporting dates and meaningful thresholds are documented in each query. Money remains integer GBP pence unless a column explicitly names a ratio, share or average. Return-like events are called credit notes because original purchase links are unavailable.

## Core analysis

| File | Business question or role | Grain and technique |
| --- | --- | --- |
| 00_schema.sql | How should source rows and money be stored? | Source-row primary key, typed fields, invoice/customer indexes |
| 01_views.sql | What is an eligible event, invoice and customer? | Fixed-period line view, invoice aggregation, customer value view |
| 02_monthly_country.sql | How do sales and credits vary by country/month? | Invoice-grain conditional aggregation, Excel input |
| 03_monthly_growth.sql | Which full months changed most? | Month grain, CTEs and LAG |
| 04_customer_rfm.sql | Which customers meet descriptive value/activity rules? | Customer grain, PERCENT_RANK and CASE |
| 05_cohort_retention.sql | Do observed customer groups keep buying? | Cohort/month grid, LEFT JOIN, DISTINCT customer denominator |
| 06_repeat_90_days.sql | Who repeated with a complete follow-up window? | Mature first-observed groups, calendar-date boundaries |
| 07_product_credit_ranking.sql | Which sufficiently covered products merit credit review? | Product grain, thresholds, DENSE_RANK, cumulative value share |
| 08_customer_concentration.sql | How concentrated is known-customer spend? | ROW_NUMBER, deterministic tie breaks, ceiling-decile population |
| 09_reconciliation.sql | Do invoice/customer totals agree with underlying lines? | Independent population/grain reconciliation |

## Extended business investigations

| File | Decision supported | Main controls |
| --- | --- | --- |
| 10_country_scorecard.sql | Prioritize country reviews | Invoice coverage, unknown-ID share and explicit ratio denominator |
| 11_purchase_intervals.sql | Describe observed buying cadence | Collapse same-day orders, LAG, exact even/odd median logic |
| 12_daily_sales_review.sql | Investigate unusual event dates | Recursive 365-day calendar, prior-only rolling means, explicit magnitude rules |
| 13_basket_affinity.sql | Propose product-pair experiment ideas | Distinct presence, ordered self-join, support/confidence/lift, 2-20-product baskets |
| 14_country_sales_bridge.sql | Explain the latest three-month sales change | Invoice-count effect, AOV effect, credit change and new-country effect |
| 15_weekday_hour_patterns.sql | Describe event timing | Complete calendar opportunities, zero-activity weekdays/hours, source timezone limit |
| 16_cohort_revenue_retention.sql | Compare customer and revenue retention | Original cohort denominator, positive revenue only, future months omitted |
| 17_complete_repeat_windows.sql | Compare 30/60/90-day outcomes fairly | Per-horizon eligibility plus a common mature comparison population |
| 18_monthly_customer_sales_mix.sql | Separate newly observed and prior buyer sales | Mutually exclusive history groups, unknown IDs and unmatched history retained |
| 19_source_quality_profile.sql | Expose data limitations by source month | Missing IDs/descriptions, repeats, invalid prices, eligibility and timestamp coverage |
| 20_customer_credit_exposure.sql | Review high known-customer credit values | Credit-only customers retained, no fabricated invoice matching or profitability claim |
| 21_customer_month_transitions.sql | Describe continued versus resumed activity | Monthly customer LAG, observed gap definitions, no campaign attribution |
| 22_data_contracts.sql | Validate the actual source and analytical populations | 26 explicit zero-violation contracts, including independent key/grain/date checks |
| 23_sql_rule_fixtures.sql | Test difficult business-rule boundaries in SQL | 28 self-contained assertions, zero failure rows expected |
| 24_concentration_and_inequality.sql | Describe concentration at two different grains | Country HHI and customer spend Gini, separate nonnegative populations |

Run all extended reports:

```bash
python scripts/run_sql_suite.py
```

The runner writes each result to `data/processed/sql_suite/`, asserts contract/fixture outcomes, and checks relationships between independently produced reports. The runtime must contain the rebuilt SQLite database. Query 23's fixtures are self-contained and can also run in an empty SQLite session.

## Interpreting advanced measures

**Basket affinity:** Lift compares observed joint basket presence with the presence expected under independence within the eligible 2-20-product invoice population. It is an association, not a causal recommendation effect. A product must occur in at least 20 co-purchase baskets for its pair to appear. Single-item and large baskets are counted as exclusions. Lift does not establish demand from customers outside the eligible basket population.

**Sales bridge:** For the same country, delta positive sales equals `(current_count - base_count) * base_AOV + current_count * (current_AOV - base_AOV)`. Subtract the change in credit value to explain delta net sales. Newly observed country sales are a separately labeled effect when the base denominator is absent. The residual is checked near zero before rounding, so the explanation cannot silently lose the interaction term.

**Rolling daily rules:** A date's comparison uses only its preceding 28 calendar days. Dates without transactions remain zero in the calendar. The first 28 dates lack a complete baseline. Large-value rules nominate transactions for investigation; they do not produce p-values, fraud labels or a statistically trained anomaly score.

**Repeat horizons:** A longer horizon can have fewer eligible customers because it requires a longer complete follow-up window. The common 90-day-mature group provides a comparable population across horizons. Recently observed repeaters are still excluded from a horizon's primary denominator if their full window has not matured.

**Cohort revenue retention:** Revenue retention divides a cohort's positive sales in month k by its own month-zero positive sales. It may exceed 100%. It is not a recurring-revenue subscription NRR measure and does not subtract matched refunds or costs.

**Concentration:** HHI is calculated on country sales-share fractions; effective equal-sized countries is its reciprocal. The Gini calculation uses nonnegative observed customer positive sales, ordered from smallest to largest with deterministic IDs. It says nothing about customer wealth or competitive market concentration.
