# Metric definitions and analytical choices

## Population

Original input: 541,909 spreadsheet rows from a historical UK online gift retailer. Each row is a product or adjustment event on an invoice. Prices are GBP. The reporting window is inclusive 2010-12-01 to exclusive 2011-12-01, a fixed twelve-month period. December 2011 is a partial month and remains in the classified source table but outside reporting views.

## Classification priority

The first matching rule wins, so audit counts partition every source row exactly once.

| Priority | Label | Rule |
| --- | --- | --- |
| 1 | non_merchandise | Stock code does not match five digits followed by zero to two letters |
| 2 | nonpositive_price | Unit price <= 0 |
| 3 | zero_quantity | Quantity = 0 |
| 4 | positive_cancellation | Invoice begins C and quantity > 0 |
| 5 | credit | Invoice begins C and quantity < 0 |
| 6 | unmarked_negative | Negative quantity without a C invoice prefix |
| 7 | sale | Remaining positive merchandise event |

This deliberately excludes postage, discounts, manual charges and other non-merchandise events. It is not an accounting ledger reconstruction. Nonpositive prices and negative non-cancellation adjustments remain auditable. Rows with missing descriptions can still be eligible when the other fields establish merchandise eligibility. Required keys, dates, quantities and prices fail validation if absent. Fractional quantities fail validation.

Money uses `Decimal(quantity) * Decimal(unit_price)` rounded half up to integer pence per line. Aggregations use integers; division by 100 occurs for presentation. This avoids binary floating-point reconciliation differences. Taxes, costs and profit cannot be established from this data.

## Duplicates and unknown customers

Exact repeats of all eight original fields are flagged after their first appearance and retained. Repeated invoice/product/quantity combinations can be real events. There is no unique source line ID that proves an ingestion error. Findings disclose the net-sales sensitivity of removing repeats. `source_row` is the original spreadsheet row number, not an inferred event identity.

Unknown customer IDs remain NULL. They contribute to merchandise sales and credits, but are excluded from customer value, concentration and cohorts. No customer identifier is imputed. The customer-level population covers identified positive-purchase customers only, not credit-only customers.

## Grain and joins

`classified_lines` has one row per source line. `v_lines` applies the period and eligibility rules. `v_invoices` aggregates to one row per invoice before customer analyses. Invoice-country and invoice-customer consistency are checked before accepting the build. This prevents counting every line as another purchase and avoids multiplying invoice-level metrics through joins.

An invoice can span multiple line timestamps. The invoice view retains its start and end timestamps. First customer purchase uses the earliest start, and last customer purchase uses the latest end. A dedicated regression fixture preserves this distinction.

## Definitions

| Metric | Numerator or calculation | Denominator or scope |
| --- | --- | --- |
| Positive sales | Sum positive eligible line pence | All eligible countries, including unknown customer IDs |
| Credit value | Absolute sum of eligible C-prefixed negative line pence | Credit events during reporting period |
| Net sales | Positive sales minus credit value | Before any costs; not profit |
| Credit-value ratio | Credit value | Positive sales value in the same event period |
| Sale invoices | Number of positive-sale invoice IDs | One invoice, not one line |
| Average sale invoice | Positive sales | Positive-sale invoices |
| Recency | Snapshot date minus date of last positive purchase | Snapshot 2011-12-01 |
| Frequency | Count positive-sale invoices | Per identified customer, in reporting window |
| Monetary value | Positive sales pence | Per identified customer, without subtracting credits |
| Top-decile share | Sales of ceiling(10% of customers) with highest spend | All identified-customer positive sales |
| Cohort retention | Distinct cohort members purchasing positively in month age k | Fixed original first-observed cohort size |
| 90-day repeat | Customers purchasing on a later calendar date in days 1 through 90 | First-observed customers whose full window ends by 2011-11-30 |

Credit notes are not linked to the original sale. A ratio can exceed 100% and cannot be interpreted as the probability a purchased unit is returned. No currency conversion is applied.

## RFM rules and limitations

Percentile ranks produce scores 1 through 5. Recency ranks are reversed; higher scores indicate a more recent purchase. Equal raw values receive equal ranks, so score bands need not have equal population counts. The first matching segment wins: high-value inactive (recency >= 90 and monetary percentile >= .75), champions (R/F/M all >= 4), one-time buyers (frequency = 1), inactive (recency >= 90), otherwise active repeat buyers.

Rules are illustrative business rules, fixed before reporting, and not trained or validated churn predictions. Historical sales of an inactive group are not revenue at risk or expected recovered sales.

## Censoring and left truncation

Only customers first observed on or before 2011-09-01 are eligible for the fixed 90-day measure. The full window must end by 2011-11-30. Same-day split invoices do not count as repeats. Cohort grids omit future months and preserve observed zeroes. First observed purchase is not confirmed acquisition because purchases before the source period are unavailable. This affects the December 2010 cohort especially.

## Validation

The pipeline compares pandas and SQL country-month totals exactly. Independent SQL checks reconcile line/invoice totals, identified-customer sales, and invoice consistency. Fixture tests exercise duplicates, NULL customers, monetary rounding, exclusions, boundaries, fan-out and censoring. The Excel builder checks the all-country total, UK selection, zero denominator, next source row, missing lookup ID and restored totals. Native desktop Excel interaction was not tested. The Power Query helper is provided as an import recipe and is not an embedded, automatically refreshing connection.

Source: Chen (2015), https://doi.org/10.24432/C5BW33, CC BY 4.0.
