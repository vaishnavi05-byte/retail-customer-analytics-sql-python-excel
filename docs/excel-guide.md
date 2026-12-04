# Using and refreshing the Excel workbook

Download `excel/Retail_Customer_Analytics.xlsx` and open it in Excel. No Python or macros are needed to explore the saved results. The workbook uses ordinary formulas and one native line chart.

## Explore

1. On **Overview**, select a country in the amber B4 cell. The four results and monthly chart use that selection.
2. On **Monthly**, inspect positive sales, credits, net sales, invoice counts, average positive invoice, credit ratio and monthly growth. Ratios use their underlying totals. Months with a zero denominator show blanks.
3. On **Customers**, enter an existing customer ID as text in amber B4. INDEX/MATCH returns recency and sales. Unknown IDs display `Unknown ID`. Filter the `CustomerValue` table to inspect the descriptive segments. This tab is global and does not use the country selector.
4. On **Cohorts**, inspect the formula-based retention heatmap. Observable future cells remain blank. Underlying active-customer counts appear beneath the rates. This tab is global.
5. On **Inputs**, inspect the SQL country-month aggregates in GBP. It is the source for the country-dependent formulas. The source attribution and country validation list are on this tab.

## Refresh the same fixed reporting period

1. Rebuild the Python/SQL pipeline.
2. In Excel, use Data > Get Data > From Text/CSV for `data/processed/monthly_country.csv`. The supplied `monthly_country.pq` illustrates the required types and pence-to-GBP conversion. Edit `CsvPath` and load to a temporary staging sheet.
3. Ensure the columns are in exactly this order: Month, Country, Sales GBP, Credits GBP, Net GBP, Sale invoices, Credit invoices. Month must remain text `YYYY-MM`. Money and counts must be numeric.
4. Replace the old **Inputs** A6:G data with the refreshed values and clear obsolete rows. Keep headers on row 5. Monthly formulas deliberately support data through row 5,000. Rebuild the workbook if that limit is exceeded.
5. If countries change, update the validation choices in Inputs J6 downward and the Overview B4 validation range. The existing file covers the delivered snapshot.
6. Customer and cohort tabs are saved analytical snapshots. Refresh them from `customer_rfm.csv` and `cohort_retention.csv`, or regenerate the workbook with the builder. They do not update just because monthly inputs were replaced.
7. Reconcile Overview positive sales, credits and net sales to `reports/metrics.json` divided by 100, with all countries selected.

Changing the reporting period also changes customer recency, cohort censoring and repeat-window eligibility. Change the SQL period and Python constants together, update the tests, rerun analysis, and rebuild the workbook. Editing a title does not change the analysis period.

## Workbook authoring

`build_workbook.mjs` uses the `@oai/artifact-tool` authoring runtime. In an environment that supplies that package, run `node excel/build_workbook.mjs`. Optionally set `RETAIL_PROJECT_ROOT` and `RETAIL_OUTPUT_DIR`. The Python pipeline and the delivered workbook do not require this package. The Power Query file is a separate import recipe; there is no embedded auto-refresh connection.

## Verified behavior

The builder recalculated totals, changed the country, tested a zero denominator, appended a temporary source row, tested an unknown customer ID, restored inputs and rendered all five tabs. The exported XLSX was independently inspected with openpyxl in read-only use. Native desktop Excel interactions and Power Query refresh were not executed. PivotTables and slicers are not included.
