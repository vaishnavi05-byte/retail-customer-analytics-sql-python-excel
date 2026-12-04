# Data dictionary

## Source workbook

| Field | Type in source | Meaning |
| --- | --- | --- |
| InvoiceNo | Mixed identifier | Invoice identifier, C prefix denotes cancellation |
| StockCode | Mixed identifier | Product or non-merchandise code |
| Description | Text, nullable | Product/event description |
| Quantity | Integer | Signed quantity |
| InvoiceDate | Datetime | Event timestamp, no timezone supplied |
| UnitPrice | Numeric GBP | Per-unit price |
| CustomerID | Numeric identifier, nullable | Observed customer identifier |
| Country | Text | Customer's recorded country |

Identifiers are stored as strings in the prepared layer. No timezone is invented.

## Local SQLite layer

`classified_lines`: source fields renamed to snake case, plus `source_row` (Excel row number), `amount_pence` (signed integer monetary amount), `classification` (mutually exclusive rule), and `duplicate_flag` (1 for exact repeated appearances after the first). Source descriptions are preserved as trimmed text. NULL customer IDs remain NULL.

`v_lines`: eligible full-period line events with `month`, `sales_pence`, and `credit_pence`.

`v_invoices`: invoice grain, with first timestamp, country/customer keys, sales/credits/net pence, and line count. Customer/country consistency is independently checked.

`v_customer_value`: identified positive-purchase customer grain, with first and last timestamps, recency days, invoice frequency and positive sales pence.

## Published analytical exports

| File | Grain | Main values |
| --- | --- | --- |
| monthly_country.csv | Country and month | Positive sales, credit and net pence, sale/credit invoice counts |
| monthly_growth.csv | Calendar month | Sales, credits, net pence, previous net pence, MoM growth and credit-value ratio |
| customer_rfm.csv | Identified positive-purchase customer | Recency/frequency/monetary pence, scores and descriptive segment |
| cohort_retention.csv | Observed cohort and observable activity month | Cohort size, active customers, month age and retention |
| repeat_90_days.csv | First observed month | Eligible customers, later-date repeat customers and rate |
| product_credits.csv | Product with threshold coverage | Sales and credit pence, invoice coverage, ratio, rank, cumulative share |
| customer_concentration.csv | Reporting population | Top-decile count and share of identified sales |
| country_net_sales.csv | Country | Net pence |
| reconciliation.csv | Validation check | Zero differences expected |
| workbook_input.json | Analysis snapshot | The same aggregates and customer rows for workbook authoring |

`reports/metrics.json` holds headline integer-pence metrics and sensitivities. `reports/cleaning_audit.csv` partitions the original rows and signed values by classification. `reports/source_manifest.json` records the source URL, attribution and hashes.

The additional `data/processed/sql_suite/` CSVs are named after SQL files 10 through 24. Their grains, decisions, denominator limits and expected validation outcomes are documented in [the SQL catalog](sql-catalog.md). They are independently executable reports from the same analytical views.
