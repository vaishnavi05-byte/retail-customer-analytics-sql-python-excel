# Retail Customer Analytics

**[Open the interactive dashboard](https://retail-customer-studio.vercel.app/)** · Public browser demo · No sign-in required

[Compare the top 500 and top 100 products](https://retail-customer-studio.vercel.app/?view=concentration&n=500&pin=100) · [Explore the analyst and all four projects](portfolio/README.md)

Choose **Ask analyst** and try “What share of revenue came from the top 75 products?” The deployed MiniLM service selects approved read-only calculations. You can inspect the SQL and result rows, ask follow-ups and save the report.

[Sales growth, customer priorities and repeat-purchase evidence](docs/decision-views.md)

**SQL / SQLite · Python / pandas · Excel**

**[Ask the retail SQL copilot](copilot/README.md)** · [Executive brief and SQL](copilot/executive-brief.html)

The top 100 SKUs generated **31.55% of net sales**. Among customers with full follow-up, **45.05% bought again within 90 days**. The [local analyst](copilot/README.md) uses FastAPI and MCP to answer questions with checked SQL, denominators and supporting rows. Run the lightweight command below from the repository root to check one metric.

```sh
python -m pip install -r copilot/requirements.txt
python copilot/retail_copilot.py "What share of net sales came from the top 100 SKUs?"
```

Investigate customer value, credit-note exposure and repeat purchasing across **541,909 public retail records**. The project combines **25 SQL scripts**, a reproducible Python pipeline, an executed analysis notebook and a **five-tab Excel workbook** with country selection and customer lookup.

[Download Excel dashboard](https://github.com/vaishnavi05-byte/retail-customer-analytics-sql-python-excel/raw/refs/heads/main/excel/Retail_Customer_Analytics.xlsx) · [Explore the SQL](sql/README.md) · [Python notebook](notebooks/retail_analysis.ipynb) · [Key findings](#key-findings)

![Excel dashboard: country selection, positive sales, credit value and monthly net-sales trends](reports/dashboard.png)

## The business question

Where should a retail analyst investigate credit notes and focus customer-retention analysis, while accounting for missing IDs, partial months and incomplete follow-up windows?

The project uses [UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail). Its reporting window covers **December 2010 through November 2011**: twelve complete months, with **511,051 eligible merchandise lines, 18,957 positive-sale invoices and 4,293 identified positive-purchase customers**. All monetary values are GBP.

## Key findings

| Finding | Verified result | Decision supported |
| --- | --- | --- |
| Known-customer sales are concentrated | The highest-spend **430 customers generate 60.51%** of identified positive sales | Review service needs and dependency on large accounts |
| Repeat purchasing needs complete follow-up | **1,496 of 3,321 eligible customers repeat within 90 days: 45.05%** | Use a mature denominator before comparing customer groups |
| Missing IDs limit customer analysis | **14.58% of positive sales** has no customer ID | Improve customer identification while retaining valid sales |
| High-value inactivity merits investigation | **108 customers** meet the descriptive inactivity rule | Propose a randomized reactivation pilot with a holdout |

Positive merchandise sales total **GBP 9,655,544.63**. Credit-note value is **GBP 304,597.42**, leaving **GBP 9,350,947.21** in net sales before costs. Credits occur during the reporting window and are not matched to original purchases; the **3.15% credit-value ratio** is not a physical-return probability.

[Full findings and sensitivities](reports/findings.md) · [Metric definitions](docs/methodology.md)

## What I built

| Layer | Implementation | Review the work |
| --- | --- | --- |
| SQL | Indexed source table, invoice-grain views, CTEs, window functions, RFM, cohorts, baskets and data contracts | [Query guide](sql/README.md), [25-query catalog](docs/sql-catalog.md) |
| Python | Source hashing, event classification, Decimal rounding, independent pandas reconciliation and tests | [Pipeline](scripts/pipeline.py), [executed notebook](notebooks/retail_analysis.ipynb) |
| Excel | Country-driven SUMIFS, INDEX/MATCH lookup, validation, conditional formatting, filterable tables and a native chart | [Workbook](excel/Retail_Customer_Analytics.xlsx), [controls and refresh guide](docs/excel-guide.md) |
| Verification | Business-rule fixtures, actual-data contracts, SQL assertions and exported-file checks | [Test source](tests/test_pipeline.py), [validation evidence](reports/deliverable_validation.json) |

```mermaid
flowchart LR
    A[Original UCI workbook] --> B[Python preparation]
    B --> C[SQLite analytical views]
    C --> D[Executed notebook]
    C --> E[Excel dashboard]
    B --> F[Independent reconciliation]
    C --> F
```

Line events are aggregated to invoice grain before measuring customer frequency. Unknown customer IDs stay in financial totals and outside identified-customer measures. Exact repeated rows remain flagged in the primary result, with their sensitivity disclosed. [Architecture and analytical model](docs/architecture.md).

## Explore the workbook

| Tab | What to investigate |
| --- | --- |
| Overview | Select a country in B4 and inspect sales, credits and monthly trends |
| Monthly | Trace SUMIFS, invoice averages, credit ratios and monthly growth |
| Customers | Enter a customer ID as text in B4, then inspect recency, value and descriptive RFM segments |
| Cohorts | Compare first-observed customer groups, with future months left blank |
| Inputs | Inspect the SQL-derived country-month inputs and source attribution |

### Customer retention

![Excel cohort heatmap: retention by first-observed purchase month, with supporting customer counts](reports/cohorts.png)

<details>
<summary>View monthly performance and customer lookup</summary>

### Monthly performance

![Monthly Excel calculations: sales, credits, invoice values and month-over-month growth](reports/monthly.png)

### Customer lookup

![Excel customer lookup: purchase dates, recency, spend and RFM segments](reports/customers.png)

</details>

The Overview country control updates the Overview and Monthly tabs. Customer and cohort views are global snapshots. The delivered workbook can be explored without Python or macros. [Workbook instructions](docs/excel-guide.md).

## Reproduce and verify

Use Python 3.11+, clone this repository, create a virtual environment, and run:

```bash
python -m pip install -r requirements.txt
python scripts/download_data.py
python scripts/pipeline.py
python tests/test_pipeline.py
python scripts/run_sql_suite.py
python scripts/build_notebook.py
python scripts/verify_deliverables.py
```

No database server or API key is required. The first download needs internet access. The source workbook hash is verified before rebuilding. Raw source files and the generated database are not committed; derived CSVs and the workbook are included.

Run one investigation directly:

```bash
python scripts/run_sql.py 06_repeat_90_days.sql
python scripts/run_sql.py 13_basket_affinity.sql --out basket_check.csv
```

[Complete setup and pipeline guide](docs/project-guide.md#reproduce-the-project) · [SQL execution guide](sql/README.md)

## Validation

| Check | Result | Evidence |
| --- | --- | --- |
| Python tests | **13 passed**, zero failures or skipped tests | [Saved test results](reports/validation.json) |
| Actual-data contracts | **26 checks**, zero violations | [Contract output](data/processed/sql_suite/22_data_contracts.csv) |
| SQL fixtures | **28 assertions**, zero failure rows | [SQL suite verification](reports/sql_suite_validation.json) |
| Notebook | **Eight executed code cells** with saved results | [Analysis notebook](notebooks/retail_analysis.ipynb) |
| SQL / Python / Excel | Exact country-month money reconciliation and saved workbook values matching SQL | [Deliverable checks](reports/deliverable_validation.json) |

The workbook's country control, customer lookup, zero-denominator behavior and next input row were checked, and all five tabs were visually reviewed. Native desktop Excel interaction and Power Query refresh were not executed. [Automated build](https://github.com/vaishnavi05-byte/retail-customer-analytics-sql-python-excel/actions/workflows/validate.yml).

## Scope and interpretation

First observed purchase is not confirmed acquisition. The 90-day measure includes only customers whose full follow-up window ends before December 2011; same-day split invoices are not repeats. The inactivity segment is a business rule, not a predictive churn model. Historical customer sales are not recoverable revenue, and unavailable cost data prevents profit analysis.

The workbook is a delivered snapshot. Refreshing monthly inputs does not automatically refresh customer or cohort snapshots. [Refresh procedure](docs/excel-guide.md) · [Full methodology](docs/methodology.md).

## Technical documentation

[Complete project guide](docs/project-guide.md) · [Architecture](docs/architecture.md) · [Data dictionary](docs/data-dictionary.md) · [SQL catalog](docs/sql-catalog.md) · [Interview guide](docs/interview-guide.md)

Portfolio by [Vaishnavi Bopche](https://github.com/vaishnavi05-byte).

Dataset: Chen, D. (2015). [Online Retail](https://doi.org/10.24432/C5BW33), UCI Machine Learning Repository. Source and derived data use **CC BY 4.0**; code and original documentation use **MIT**. [Attribution](DATA_ATTRIBUTION.md) · [License](LICENSE).

Other projects: [Margin Atlas Decision Studio](https://github.com/vaishnavi05-byte/margin-atlas-mysql) · [Olist Operations Studio](https://github.com/vaishnavi05-byte/ecommerce-sales-analysis)
