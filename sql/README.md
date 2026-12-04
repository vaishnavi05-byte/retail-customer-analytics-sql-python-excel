# SQL analysis and review guide

This directory contains **25 executable SQLite scripts**, numbered `00` through `24`. SQL defines the analytical populations and owns the sales, customer, cohort, basket and credit investigations. Python prepares the source, loads SQLite, executes the scripts and independently reconciles the monetary results.

**Dialect:** SQLite 3.35+. **Reporting period:** 1 December 2010 through 30 November 2011. **Money:** integer GBP pence unless a result column explicitly represents a share, rate or average.

## Start reviewing here

| Question to demonstrate | File | Explain in an interview |
| --- | --- | --- |
| Why does invoice grain matter? | [01_views.sql](01_views.sql) | Aggregate line events before calculating customer frequency or joining invoice measures |
| How does monthly growth work? | [03_monthly_growth.sql](03_monthly_growth.sql) | CTE aggregation, chronological LAG, NULL growth when a denominator is absent |
| How are customers segmented? | [04_customer_rfm.sql](04_customer_rfm.sql) | Percentile scores, tied values, recency direction and descriptive rule precedence |
| How do you avoid biased repeat rates? | [06_repeat_90_days.sql](06_repeat_90_days.sql) | Complete follow-up, day-90 boundary and same-day split invoices |
| What does a basket association mean? | [13_basket_affinity.sql](13_basket_affinity.sql) | Product presence, one unordered pair per invoice, support, confidence and lift |
| Can a sales-change explanation reconcile? | [14_country_sales_bridge.sql](14_country_sales_bridge.sql) | Count/AOV effects, credit change, absent baseline and checked residual |
| How do you verify the actual build? | [22_data_contracts.sql](22_data_contracts.sql) | Independent key, population, date and monetary checks with explicit violation counts |
| How do you test the boundaries in SQL? | [23_sql_rule_fixtures.sql](23_sql_rule_fixtures.sql) | Self-contained fixture inputs, expected outcomes and zero failure rows |

## Execution order

1. From the repository root, run `python scripts/download_data.py` and `python scripts/pipeline.py`. The pipeline runs `00_schema.sql` and `01_views.sql`, loads the classified original rows, and exports core results from files `02` through `09`.
2. Run individual analytical files using the read-only runner:

   ```bash
   python scripts/run_sql.py 03_monthly_growth.sql
   python scripts/run_sql.py 06_repeat_90_days.sql
   python scripts/run_sql.py 13_basket_affinity.sql --out basket_check.csv
   ```

3. Run `python scripts/run_sql_suite.py` to execute files `10` through `24`, write their CSV outputs, and enforce data contracts, SQL fixtures and cross-report reconciliations.

The local database is `data/processed/retail.sqlite`. It is generated rather than committed. Query 23 is self-contained and can run independently in an empty SQLite session. Schema/view files `00` and `01` create database objects and are not part of the read-only analytical runner.

## Files and outputs

| Range | Role | Output location |
| --- | --- | --- |
| 00–01 | Source table, indexes and analytical views | Local SQLite database |
| 02–08 | Core monthly, customer, product, cohort and repeat analysis | `data/processed/` |
| 09 | Core reconciliation | `data/processed/reconciliation.csv` |
| 10–21 | Extended business and source-quality investigations | `data/processed/sql_suite/` |
| 22 | 26 actual-data contracts, zero violations expected | `data/processed/sql_suite/22_data_contracts.csv` |
| 23 | 28 SQL fixture assertions, zero failure rows expected | `data/processed/sql_suite/23_sql_rule_fixtures.csv` |
| 24 | Country and customer concentration measures | `data/processed/sql_suite/24_concentration_and_inequality.csv` |

## Definitions that affect the SQL

- Positive merchandise sales and credit notes have separate eligibility rules. Their difference is net sales before costs.
- Missing customer IDs remain in sales totals and outside identified-customer measures.
- Cohorts describe first observed purchase, not confirmed acquisition. Unobserved future months remain absent.
- The primary result retains exact duplicate-looking rows. The reported sensitivity shows the effect of removing later repeated appearances.
- RFM inactivity rules are descriptive. Product affinity is an association, and rolling daily rules nominate events for review.
- SQL source is explicitly included in GitHub language detection. The generated notebook is identified separately; Python and JavaScript source keep their own language labels.

[Every query and its business purpose](../docs/sql-catalog.md) · [Methodology](../docs/methodology.md) · [Schema and data dictionary](../docs/data-dictionary.md) · [Saved SQL suite verification](../reports/sql_suite_validation.json)
