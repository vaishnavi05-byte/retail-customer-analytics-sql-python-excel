# Retail Customer Analytics

**Customer value, credit-note exposure and repeat purchasing with SQL, Python and Excel.**

[![Analysis validation](https://github.com/vaishnavi05-byte/retail-customer-analytics-sql-python-excel/actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/vaishnavi05-byte/retail-customer-analytics-sql-python-excel/actions/workflows/validate.yml)
![SQL database](https://img.shields.io/badge/SQL-SQLite-336791)
![Python analysis](https://img.shields.io/badge/Python-pandas%20%2B%20NumPy-3776AB)
![Excel dashboard](https://img.shields.io/badge/Excel-Dashboard-217346)

An analysis of **541,909 public retail records**, built to answer three practical questions: where credit notes need investigation, how much sales depend on high-value customers, and which observed customers return to buy again. The project combines **25 SQL scripts**, a reproducible Python pipeline, an executed notebook and a **five-tab Excel workbook**.

This is a portfolio study using historical data. Its outputs are analytical findings and proposed investigations, with the definitions and validation needed to reproduce them.

**Start here:** [SQL review guide](../sql/README.md) · [Executed Python notebook](../notebooks/retail_analysis.ipynb) · [Excel workbook](../excel/Retail_Customer_Analytics.xlsx) · [Business findings](../reports/findings.md)

![Excel overview with a country selector, sales and credit metrics, and monthly net-sales chart](../reports/dashboard.png)

## Contents

- [Project overview](#project-overview)
- [Business questions](#business-questions)
- [Dataset and reporting scope](#dataset-and-reporting-scope)
- [Technical stack](#technical-stack)
- [Data pipeline](#data-pipeline)
- [SQL data model](#sql-data-model)
- [SQL investigations](#sql-investigations)
- [Python workflow](#python-workflow)
- [Excel dashboard gallery](#excel-dashboard-gallery)
- [Metric definitions and results](#metric-definitions-and-results)
- [Findings and proposed decisions](#findings-and-proposed-decisions)
- [Validation and evidence](#validation-and-evidence)
- [Repository layout](#repository-layout)
- [Reproduce the project](#reproduce-the-project)
- [Excel refresh](#excel-refresh)
- [Analytical limitations](#analytical-limitations)
- [Possible extensions](#possible-extensions)
- [Documentation and interview preparation](#documentation-and-interview-preparation)
- [Author and attribution](#author-and-attribution)

## Project overview

Retail sales totals can conceal credit-note exposure, concentration in a small customer group, and weak repeat purchasing. They can also become misleading when missing customer IDs, repeated rows, partial months or line-item joins are handled incorrectly.

This project follows the analysis from the original workbook to the final decision:

1. Preserve source events and document their eligibility.
2. Build SQL views at line, invoice and customer grain.
3. Measure sales, credits, customer value, repeat purchasing and cohorts.
4. Reconcile SQL results against independent Python calculations.
5. Present the results in Excel and an executed notebook.
6. Connect each recommendation to an observed measure and a proposed follow-up.

The reporting period contains **twelve complete months, December 2010 through November 2011**. Every monetary figure is GBP. Costs are unavailable, so net sales represent positive merchandise sales less credit-note value, before costs.

## Business questions

| Question | Analysis | Decision supported |
| --- | --- | --- |
| How are sales and credits changing? | Monthly trends, country summaries and daily review rules | Investigate changes without comparing incomplete months |
| Which products have substantial credit exposure? | Product credit ranking with sales and invoice minimums | Review original invoices and credit reasons |
| How concentrated is customer sales value? | Spend deciles, concentration and customer RFM | Prioritize account service and understand dependency |
| Do customers return within 90 days? | Complete follow-up windows and first-observed cohorts | Establish a repeat-purchase baseline |
| Which customers have become inactive? | Explicit recency and spend rules | Propose a targeted reactivation experiment |
| Which products occur together in baskets? | Product support, confidence and lift | Form merchandising hypotheses for testing |
| What explains a country's net-sales change? | Invoice-count, average-invoice and credit-value bridge | Separate the arithmetic contributions to a change |

## Dataset and reporting scope

The project uses [UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail), a historical transaction dataset from a UK online retailer. The original download is unchanged; filtering and classification occur in the prepared analytical layer.

| Population or asset | Verified size or scope |
| --- | --- |
| Original workbook | 541,909 rows and eight source columns |
| Source timestamp range | 1 December 2010 to 9 December 2011 |
| Reporting window | 1 December 2010 to 30 November 2011, inclusive |
| Eligible reporting events | 511,051 merchandise sale and credit lines |
| Positive-sale invoices | 18,957 |
| Identified positive-purchase customers | 4,293 |
| Analytical SQL files | 25, numbered 00 through 24 |
| Excel workbook | Overview, Monthly, Customers, Cohorts and Inputs |

The source columns are `InvoiceNo`, `StockCode`, `Description`, `Quantity`, `InvoiceDate`, `UnitPrice`, `CustomerID` and `Country`. An invoice beginning with `C` denotes a cancellation in the source documentation. Eligible negative cancellation lines are reported as credit-note events.

The downloader verifies a fixed SHA-256 hash before accepting the workbook. Raw files and the generated SQLite database stay outside Git; the repository includes derived CSVs, notebook outputs, the Excel workbook and the download script.

[Data dictionary](../docs/data-dictionary.md) · [Source manifest](../reports/source_manifest.json) · [Dataset attribution](../DATA_ATTRIBUTION.md)

## Technical stack

| Layer | Tools | Role in the project |
| --- | --- | --- |
| Database and querying | SQLite 3.35+, SQL | Typed source table, indexes, analytical views, CTEs, joins and window functions |
| Data preparation | Python, pandas, NumPy | Schema validation, classification, source-to-report preparation and independent aggregation |
| Monetary calculations | Python Decimal, integer pence | Explicit line rounding and exact monetary reconciliation |
| Analysis notebook | Jupyter notebook format | Eight executed code cells with SQL results and analytical explanations |
| Spreadsheet reporting | Excel | SUMIFS, INDEX/MATCH, validation, conditional formatting, filterable tables and a native chart |
| Spreadsheet import recipe | Power Query M | Typed CSV import and conversion from pence to GBP |
| Workbook authoring | JavaScript, `@oai/artifact-tool` | Reproducible workbook creation, recalculation, rendering and export in a compatible runtime |
| Verification and version control | unittest, Git, GitHub Actions | Business-rule tests, full rebuilds and saved evidence |

Python and SQLite are sufficient to rebuild the analysis. The delivered workbook can be opened and explored directly in Excel. Its authoring runtime is only needed when regenerating the workbook programmatically.

## Data pipeline

```mermaid
flowchart TD
    A[Original UCI workbook] --> B[Python validation and event classification]
    B --> C[SQLite classified source table]
    C --> D[Eligible line and invoice views]
    D --> E[SQL customer, cohort and sales investigations]
    E --> F[Analytical CSV exports and executed notebook]
    F --> G[Excel dashboard]
    B --> H[Independent pandas aggregation]
    E --> I[Country-month reconciliation]
    H --> I
```

| Stage | Implementation | Output |
| --- | --- | --- |
| Download and verify | [download_data.py](../scripts/download_data.py) | Original archive, extracted workbook and source hashes |
| Validate and classify | [pipeline.py](../scripts/pipeline.py) | Every source row retained with a classification and repeated-row flag |
| Create the database | [00_schema.sql](../sql/00_schema.sql) | `classified_lines` and three lookup indexes |
| Establish analytical grain | [01_views.sql](../sql/01_views.sql) | Eligible lines, aggregated invoices and customer value views |
| Execute core analysis | [SQL files 02–09](../docs/sql-catalog.md#core-analysis) | Sales, customers, cohorts, credits and reconciliation exports |
| Execute extended investigations | [run_sql_suite.py](../scripts/run_sql_suite.py) | Fifteen additional report and validation outputs |
| Present and verify | [Notebook](../notebooks/retail_analysis.ipynb), [Excel](../excel/Retail_Customer_Analytics.xlsx) | Findings, charts, controls and saved verification evidence |

## SQL data model

The model uses one persisted source table and three derived views. It preserves the distinction between a line event, an invoice and a customer.

| Object | Grain | Important fields and calculations |
| --- | --- | --- |
| `classified_lines` | One original spreadsheet row | `source_row` primary key, invoice/product/customer identifiers, timestamp, quantity, unit price, integer `amount_pence`, classification and duplicate flag |
| `v_lines` | One eligible merchandise event in the reporting period | Reporting month, positive sales pence and absolute credit value pence |
| `v_invoices` | One invoice | Start/end timestamps, customer/country, sales, credits, net value and line count |
| `v_customer_value` | One identified positive-purchase customer | First/last observed purchase, recency days, invoice frequency and positive-sales monetary value |

Indexes support invoice lookup, customer/date lookup and country/date lookup. Invoice customer and country consistency are checked independently. An invoice can span multiple line timestamps, so the model retains both its earliest and latest event times.

**Why aggregate invoices first?** Two product lines on one invoice represent one purchase. Customer frequency is calculated after invoice aggregation, preventing a multi-line purchase from becoming multiple purchases. Money is reconciled back to the original eligible line population.

[Detailed architecture](../docs/architecture.md) · [Schema](../sql/00_schema.sql) · [Views](../sql/01_views.sql)

## SQL investigations

SQL contains the business calculations, with Python executing the queries and checking their results.

| Investigation | SQL source | Techniques demonstrated |
| --- | --- | --- |
| Monthly net-sales change | [03_monthly_growth.sql](../sql/03_monthly_growth.sql) | CTEs, `LAG`, conditional totals and protected denominators |
| Descriptive RFM segmentation | [04_customer_rfm.sql](../sql/04_customer_rfm.sql) | `PERCENT_RANK`, tied-value handling and explicit segment precedence |
| Observed cohort retention | [05_cohort_retention.sql](../sql/05_cohort_retention.sql) | Cohort/calendar grid, `LEFT JOIN` and distinct customer counts |
| Complete 90-day repeats | [06_repeat_90_days.sql](../sql/06_repeat_90_days.sql) | Date boundaries, maturity eligibility and conditional aggregation |
| Product credit review | [07_product_credit_ranking.sql](../sql/07_product_credit_ranking.sql) | Minimum coverage, `DENSE_RANK` and cumulative value share |
| Customer concentration | [08_customer_concentration.sql](../sql/08_customer_concentration.sql) | `ROW_NUMBER`, deterministic tie breaks and a ceiling-decile population |
| Daily event review | [12_daily_sales_review.sql](../sql/12_daily_sales_review.sql) | Recursive calendar and trailing windows excluding the current day |
| Product-pair affinity | [13_basket_affinity.sql](../sql/13_basket_affinity.sql) | Distinct basket presence, self-joins, support, confidence and lift |
| Country sales bridge | [14_country_sales_bridge.sql](../sql/14_country_sales_bridge.sql) | Decomposition, missing baseline handling and a checked residual |
| Fair repeat-horizon comparison | [17_complete_repeat_windows.sql](../sql/17_complete_repeat_windows.sql) | Per-horizon eligibility and a shared mature comparison population |
| Source-data contracts | [22_data_contracts.sql](../sql/22_data_contracts.sql) | Independent key, type, date, population and monetary checks |
| SQL rule fixtures | [23_sql_rule_fixtures.sql](../sql/23_sql_rule_fixtures.sql) | Self-contained boundary cases returning only failed assertions |

For example, the monthly-growth query calculates the preceding month's net sales before evaluating growth:

```sql
WITH monthly AS (
    SELECT month,
           SUM(sales_pence) AS sales_pence,
           SUM(credit_pence) AS credit_pence,
           SUM(sales_pence - credit_pence) AS net_pence
    FROM v_lines
    GROUP BY month
), lagged AS (
    SELECT *,
           LAG(net_pence) OVER (ORDER BY month) AS previous_net_pence
    FROM monthly
)
SELECT *,
       ROUND(1.0 * (net_pence - previous_net_pence)
             / NULLIF(previous_net_pence, 0), 6) AS mom_net_growth,
       ROUND(1.0 * credit_pence / NULLIF(sales_pence, 0), 6)
             AS credit_value_ratio
FROM lagged
ORDER BY month;
```

The earliest month has no preceding observation, so its growth remains unavailable. December 2011 never enters this calculation because it is incomplete.

[Browse all 25 SQL files](../sql/) · [Complete query catalog and interpretation](../docs/sql-catalog.md)

## Python workflow

The pipeline validates the expected source columns and required fields, rejects fractional quantities, normalizes identifiers, and assigns each row one mutually exclusive classification. Monetary amounts use Decimal multiplication and half-up rounding to integer pence.

The source-wide classification audit records:

| Classification present in this source | Rows | Treatment |
| --- | ---: | --- |
| Positive merchandise sale | 527,725 | Eligible when inside the reporting window |
| Merchandise credit | 8,704 | Eligible credit value when inside the reporting window |
| Non-merchandise | 2,995 | Preserved and excluded from merchandise reporting |
| Nonpositive price | 2,485 | Preserved and excluded from merchandise reporting |
| **Total source rows** | **541,909** | All original rows accounted for |

These counts cover the entire source, including partial December 2011. The smaller reporting population of 511,051 lines also applies the full-month date bounds.

Three decisions protect the analysis:

- **Missing customer IDs:** sales remain in financial totals; unknown IDs are excluded from customer-level populations.
- **Repeated appearances:** the 5,268 exact repeated rows after their first appearance are flagged and retained; a separate sensitivity shows the effect of removing them.
- **Independent reconciliation:** pandas groups country-month sales and credits separately from SQL, then compares every monetary total exactly.

The [executed notebook](../notebooks/retail_analysis.ipynb) explains the quality audit, monthly trends, customer concentration, RFM groups, cohorts, complete repeat windows, product credits and reconciliation. [Preparation source](../scripts/pipeline.py) · [Classification audit](../reports/cleaning_audit.csv).

## Excel dashboard gallery

### Country overview

Select a country in the amber **Overview B4** control. Positive sales, credit value, net sales, the credit-value ratio and the monthly chart update from the selected population. The opening screenshot above shows all countries.

### Monthly performance

The Monthly tab exposes the calculations behind the headline results: sales, credits, net sales, positive-sale invoice counts, average invoice value, credit ratio and month-over-month growth. Conditional formatting makes months with higher credit exposure easier to inspect.

![Monthly Excel analysis with sales, credits, average invoice value and monthly growth](../reports/monthly.png)

### Customer lookup and segments

Enter an existing customer ID as text in **Customers B4** to retrieve recency and positive sales through INDEX/MATCH. Unknown IDs display `Unknown ID`. The filterable table contains all 4,293 identified positive-purchase customers; the preview shows its first rows. This is a global view, separate from the country selector.

![Excel customer lookup, purchase dates, RFM scores and descriptive customer segments](../reports/customers.png)

### Cohort retention

The heatmap divides each observable month's active customers by the original first-observed cohort size. Supporting counts sit beneath the rates. Future months remain blank, and month zero equals 100%.

![Excel cohort retention heatmap with underlying active-customer counts](../reports/cohorts.png)

| Tab | Reader task | Excel implementation |
| --- | --- | --- |
| Overview | Explore a country's monthly sales and credit exposure | Country validation list, linked totals, guarded ratio and native line chart |
| Monthly | Inspect the calculations and changes | SUMIFS, arithmetic, invoice averages and conditional formatting |
| Customers | Look up a customer and filter descriptive segments | INDEX/MATCH, missing-ID guard and a filterable table |
| Cohorts | Compare observable customer retention | Formula-linked counts, fixed cohort denominators and a heatmap |
| Inputs | Trace the country-month source and selection list | SQL-derived GBP inputs, source attribution and a filterable table |

The workbook is delivered with saved results. It has no macros. A separate [Power Query recipe](../excel/monthly_country.pq) supports typed CSV import; it is not an embedded automatic-refresh connection. [Open the workbook](../excel/Retail_Customer_Analytics.xlsx) · [Use and refresh instructions](../docs/excel-guide.md).

## Metric definitions and results

| Metric | Verified result | Definition and population |
| --- | ---: | --- |
| Positive merchandise sales | GBP 9,655,544.63 | Eligible positive line amounts, including unknown customer IDs |
| Credit-note value | GBP 304,597.42 | Absolute eligible cancellation-credit value during the reporting window |
| Net merchandise sales | GBP 9,350,947.21 | Positive sales less credit-note value, before costs |
| Credit-value ratio | 3.15% | Credit value divided by positive sales in the same event period |
| Positive-sale invoices | 18,957 | Distinct positive-sale invoices after aggregation from line grain |
| Identified positive-purchase customers | 4,293 | Known customer IDs with at least one eligible positive purchase |
| Top-decile sales share | 60.51% | Positive sales of the highest-spend 430 customers divided by all identified-customer positive sales |
| Complete 90-day repeat rate | 45.05% | 1,496 later-date repeat buyers divided by 3,321 customers with complete follow-up |
| Unidentified sales share | 14.58% | Positive sales without a customer ID divided by all positive sales |
| High-value inactive customers | 108 | Recency of at least 90 days and spend at or above the 75th customer percentile |

Counts, rates and monetary values use their own defined populations. Customer findings do not cover anonymous sales, and a credit-value ratio does not measure the probability of a physical return.

[Machine-readable metrics](../reports/metrics.json) · [Complete definitions](../docs/methodology.md)

## Findings and proposed decisions

| Finding | Evidence | Proposed next step |
| --- | --- | --- |
| Customer sales are concentrated | The top 430 customers account for 60.51% of identified positive sales | Review service needs and dependency on large accounts |
| High-value inactivity merits review | 108 inactive high-value customers previously generated GBP 442,570.72 in positive sales | Design a small randomized reactivation pilot with a holdout |
| Customer identification limits coverage | GBP 1,407,708.41 of positive sales has no customer ID | Investigate checkout identification and source capture |
| Product credit exposure varies substantially | Product 23166 has a 95.13% credit-value ratio after the GBP 1,000 / 10-invoice minimums | Examine original invoices, bulk adjustments and credit reasons |
| November has the highest full-month net sales | November 2011 net sales are GBP 1,432,731.70 | Review the contributing countries and invoice-value changes |

These recommendations are proposed investigations. The data does not establish realized campaign uplift or recoverable sales. Historical spend in an inactive group is not a forecast of what an intervention will recover.

The duplicate sensitivity changes net sales from **GBP 9,350,947.21** to **GBP 9,330,523.44** if later exact repeats are removed. The largest positive invoice accounts for approximately **0.80%** of positive sales. Both are disclosed rather than silently removed.

[Full findings and next steps](../reports/findings.md)

## Validation and evidence

| Verification | Delivered result | Evidence |
| --- | --- | --- |
| Python business-rule and full-build tests | 13 passed, zero failures, zero skipped | [Test source](../tests/test_pipeline.py), [saved result](../reports/validation.json) |
| Source-data contracts | 26 zero-violation checks | [Contract SQL](../sql/22_data_contracts.sql), [actual results](../data/processed/sql_suite/22_data_contracts.csv) |
| SQL fixture assertions | 28 assertions, zero failure rows | [Fixture SQL](../sql/23_sql_rule_fixtures.sql), [suite evidence](../reports/sql_suite_validation.json) |
| SQL / pandas money reconciliation | Exact agreement for each country-month's sales and credits | [Pipeline](../scripts/pipeline.py), [core reconciliation](../data/processed/reconciliation.csv) |
| Extended SQL reports | All 15 executed, with cross-query reconciliations | [SQL suite verification](../reports/sql_suite_validation.json) |
| Notebook | Eight executed code cells with saved outputs | [Notebook](../notebooks/retail_analysis.ipynb) |
| Excel calculation and controls | Totals, country selection, zero denominator, extra input row and missing lookup ID checked | [Workbook checks](../reports/excel_validation.json) |
| Saved deliverables | Exported workbook values match SQL, with no cell errors in the saved-file scan | [Deliverable verification](../reports/deliverable_validation.json) |
| Continuous integration | Source download, rebuild, tests, SQL suite, notebook execution and deliverable verification | [GitHub Actions](https://github.com/vaishnavi05-byte/retail-customer-analytics-sql-python-excel/actions/workflows/validate.yml) |

The tests cover day-90 versus day-91 repeats, same-day split invoices, incomplete follow-up, retained duplicates, unknown customer IDs, fractional quantities, invoice timestamp spans, cohort blanks, monetary rounding and invoice-grain counting.

Excel calculations were verified in the authoring engine, and the exported workbook was independently inspected. Native desktop Excel interaction and Power Query refresh were not executed.

## Repository layout

```text
retail-customer-analytics-sql-python-excel/
├── README.md
├── sql/
│   ├── README.md                         SQL execution and review guide
│   ├── 00_schema.sql                     Source table and indexes
│   ├── 01_views.sql                      Line, invoice and customer views
│   └── 02_...sql through 24_...sql        Reports, contracts and fixtures
├── scripts/
│   ├── download_data.py                  Original source and hash verification
│   ├── pipeline.py                       Preparation, loading and reconciliation
│   ├── run_sql.py                        Run one analytical query
│   ├── run_sql_suite.py                  Run extended reports and SQL checks
│   ├── build_notebook.py                 Build and execute the notebook
│   └── verify_deliverables.py            Inspect saved workbook and evidence
├── tests/test_pipeline.py                Business-rule and full-build tests
├── notebooks/retail_analysis.ipynb        Executed analysis
├── excel/
│   ├── Retail_Customer_Analytics.xlsx     Delivered workbook
│   ├── build_workbook.mjs                Workbook authoring source
│   └── monthly_country.pq                Power Query import recipe
├── data/
│   ├── raw/                             Original files, excluded from Git
│   └── processed/                       Published CSVs and SQL suite results
├── reports/                             Findings, metrics, previews and validation
├── docs/                                Architecture, methodology and guides
├── .github/workflows/validate.yml        Automated rebuild
├── requirements.txt
├── DATA_ATTRIBUTION.md
└── LICENSE
```

## Reproduce the project

### Prerequisites and clone

Use Python 3.11+ and Git, with internet access for the first source download. The included workflow runs Python 3.12. No database server or API key is required. Excel is needed to interact with the workbook; it is not needed to run the SQL analysis.

```bash
git clone https://github.com/vaishnavi05-byte/retail-customer-analytics-sql-python-excel.git
cd retail-customer-analytics-sql-python-excel
python -m venv .venv
```

Activate the environment in Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Or activate it on macOS/Linux:

```bash
source .venv/bin/activate
```

### Install and rebuild

```bash
python -m pip install -r requirements.txt
python scripts/download_data.py
python scripts/pipeline.py
python tests/test_pipeline.py
python scripts/run_sql_suite.py
python scripts/build_notebook.py
python scripts/verify_deliverables.py
```

The pipeline rebuilds the project-owned database at `data/processed/retail.sqlite` and regenerates the analytical CSVs, findings and workbook input snapshot. The delivered XLSX is a saved snapshot; the final verifier checks it against this fixed-period analysis. Programmatic Excel regeneration requires the separate authoring runtime described in the [Excel guide](../docs/excel-guide.md#workbook-authoring).

### Run an individual SQL investigation

```bash
python scripts/run_sql.py 03_monthly_growth.sql
python scripts/run_sql.py 06_repeat_90_days.sql
python scripts/run_sql.py 13_basket_affinity.sql --out basket_check.csv
```

The SQL runner uses the rebuilt database in read-only mode. Files `00` and `01` are created by the pipeline rather than this runner. The extended suite writes its outputs to `data/processed/sql_suite/` and fails if its contracts or fixtures do not pass.

### Explore the outputs

Read the executed notebook directly on GitHub, download the Excel workbook from its file page, or inspect the published CSVs without rebuilding. For interactive notebook work, use an existing Jupyter installation or install Jupyter separately in the virtual environment.

## Excel refresh

Rebuild the analysis, then import the refreshed `monthly_country.csv` using Excel's CSV import or the provided Power Query recipe. Keep money numeric and divide the canonical pence values by 100 for the GBP input columns.

The Monthly formulas support input records through row 5,000. If replacing source values manually, clear obsolete rows and preserve the column order and reporting period. Customer and cohort tabs are separate analytical snapshots and require their own refresh or a workbook rebuild.

Changing the reporting period also changes recency, cohorts and repeat-window eligibility. Update the SQL bounds, Python constants, tests and workbook together. [Complete refresh procedure](../docs/excel-guide.md).

## Analytical limitations

- **Historical scope:** the results describe this dataset and reporting window, not current retail conditions.
- **Credit timing:** credit notes are not matched to original sales or physical return reasons. A credit-value ratio can exceed 100%.
- **Profitability:** costs, taxes and marketing exposure are not available, so the project does not estimate profit or causal promotion impact.
- **Observed customer history:** first observed purchase is not confirmed acquisition. The December 2010 cohort can include existing customers.
- **Follow-up eligibility:** recent customers are excluded from a repeat horizon until their full observation window is available.
- **Descriptive inactivity:** the RFM rule is a business rule, not a trained churn prediction. Prior sales are not recoverable revenue.
- **Basket coverage:** affinity analysis covers invoices with 2–20 distinct eligible products and product pairs present in at least 20 baskets. It does not represent every invoice.

Filtering rules, missing-ID coverage, sensitivity analysis and denominator choices are documented in the [methodology](../docs/methodology.md) and [SQL catalog](../docs/sql-catalog.md).

## Possible extensions

Future work could add linked credit-to-sale records and reason codes, cost data for contribution analysis, or a temporally validated customer prediction task with a defined outcome. A reactivation experiment would need suitable contact data, consent and a randomized holdout before reporting incremental results. These extensions are not part of the delivered implementation.

## Documentation and interview preparation

| Document | What it explains |
| --- | --- |
| [Architecture](../docs/architecture.md) | Components, data grain, dependency flow and rebuild boundaries |
| [Data dictionary](../docs/data-dictionary.md) | Source fields, prepared columns, views and export meanings |
| [Methodology](../docs/methodology.md) | Eligibility, money, duplicates, missing IDs, RFM and censoring |
| [SQL review guide](../sql/README.md) | Where to start reviewing and how to execute the queries |
| [Full SQL catalog](../docs/sql-catalog.md) | Every query's business purpose and analytical controls |
| [Excel guide](../docs/excel-guide.md) | Controls, formulas, refresh steps and authoring requirements |
| [Findings](../reports/findings.md) | Verified results, recommendations and sensitivities |
| [Interview guide](../docs/interview-guide.md) | Project explanation, technical questions, exercises and resume bullets |

A useful interview walkthrough starts with one country in Excel, traces its monthly result to SQL, explains the invoice grain, and then demonstrates why incomplete 90-day windows must leave the customer denominator.

## Author and attribution

Portfolio project by [Vaishnavi Bopche](https://github.com/vaishnavi05-byte).

Dataset: Chen, D. (2015). [Online Retail](https://doi.org/10.24432/C5BW33). UCI Machine Learning Repository. Source and derived data retain **CC BY 4.0** attribution. Repository code and original documentation use **MIT**. [Dataset transformations and license details](../DATA_ATTRIBUTION.md) · [Code license](../LICENSE).
