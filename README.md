# Retail Customer Analytics

**SQL, Python and Excel analysis of customer value, credit notes and repeat purchasing.**

A retail operations team needs to know which credit-note patterns merit investigation, how concentrated customer sales are, and which customers have stopped buying recently. This project turns 541,909 public transaction records into a reproducible analysis and an Excel workbook. It is a historical portfolio study, with proposed actions rather than claimed business impact.

[Open the executed notebook](notebooks/retail_analysis.ipynb) · [Download the Excel workbook](excel/Retail_Customer_Analytics.xlsx) · [Read the findings](reports/findings.md) · [Review SQL](sql/)

![Excel dashboard with a country selector and monthly net-sales trend](reports/dashboard.png)

## Findings

Reporting window: **1 December 2010 to 30 November 2011**, twelve complete months. Eligible merchandise only, GBP.

| Result | Interpretation |
| --- | --- |
| GBP 9.35 million net sales | GBP 9.66 million positive sales minus GBP 304,597 credit-note value, before costs |
| 60.51% top-decile customer sales share | 430 customers generate this share of identified-customer positive sales |
| 45.05% 90-day repeat rate | 1,496 of 3,321 customers with complete follow-up windows purchased on a later date within 90 days |
| 14.58% unidentified sales | Retained in sales totals, excluded from customer-level analysis |
| 108 high-value inactive customers | Descriptive recency/spend rule, not predictive churn |

Credit value is recorded when a credit note occurs. It is not linked to the original purchase and is not a physical return probability. The source has no costs, so net sales must not be called profit. [Full definitions and sensitivities](docs/methodology.md).

## Skills demonstrated

| Tool | Evidence |
| --- | --- |
| SQL / SQLite | 25 numbered scripts: schema, indexed views, invoice-grain aggregation, CTEs, window functions, baskets, sales bridges, cohorts, source contracts and executable SQL fixtures |
| Python | pandas/NumPy ETL, decimal-to-integer money calculations, missing-ID handling, auditable classification, source hashing, executed notebook and 13 tests |
| Excel | Five tabs, country-driven SUMIFS, INDEX/MATCH customer lookup, guarded ratios, data validation, filterable tables, conditional formatting, cohort heatmap and native chart |
| Reproducibility | Original source download and hash verification, CSV evidence, cross-tool reconciliation and GitHub Actions |
| Business analysis | Explicit metric definitions, censoring controls, credit investigation priorities and a proposed reactivation experiment |

## Run the project

Requires Python 3.11+ and internet for the first dataset download. No database server, API key or paid service is required. Run from this repository's root. Jupyter is optional because the delivered notebook already contains executed outputs.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux instead: source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/download_data.py
python scripts/pipeline.py
python tests/test_pipeline.py
python scripts/run_sql_suite.py
python scripts/build_notebook.py
python scripts/verify_deliverables.py
```

The pipeline rebuilds the project-owned SQLite database at `data/processed/retail.sqlite` and regenerates the published analysis CSVs and findings. The workbook is a delivered snapshot. Its saved values are checked against the same fixed-period build. [Excel use, refresh and authoring instructions](docs/excel-guide.md).

Run an individual analytical SQL script:

```bash
python scripts/run_sql.py 03_monthly_growth.sql
python scripts/run_sql.py 05_cohort_retention.sql --out cohort_check.csv
```

## Data flow and analysis design

```mermaid
flowchart LR
    A[Original UCI workbook] --> B[Python classification and money normalization]
    B --> C[SQLite source table]
    C --> D[Eligible line view]
    D --> E[Invoice view]
    E --> F[Customer and cohort queries]
    D --> G[Product and monthly queries]
    F --> H[CSV evidence and notebook]
    G --> H
    H --> I[Excel workbook]
    B --> J[Independent pandas reconciliation]
    G --> J
```

The analytical period excludes partial December 2011. Customer analyses exclude unknown IDs while sales retain them. Exact duplicate-looking rows remain in the primary result, with their sensitivity disclosed. Future cohort cells remain blank. A 90-day repeat denominator includes only customers with a complete observation window.

## Repository map

```text
sql/                    00 schema, 01 views, 02-24 reports and SQL validation
scripts/                Download, ETL, SQL runner, notebook and validation
tests/                  Adversarial business-rule fixtures and full-build check
notebooks/              Executed retail_analysis.ipynb
excel/                  Delivered XLSX, authoring source and Power Query recipe
data/raw/               Original download location, excluded from Git
data/processed/         Published analytical CSVs and workbook input snapshot
reports/                Findings, metrics, audit, hashes and dashboard previews
docs/                   Methodology, dictionary, Excel and interview guides
.github/workflows/      Automated rebuild and validation
```

## Validation

The delivered build passed **13 Python tests, 26 source-data contracts and 28 SQL fixture assertions**. SQL and pandas reconcile country-month sales and credit totals exactly in integer pence. Invoice totals and customer totals reconcile to their source populations. Extended SQL reports also reconcile daily/monthly totals, the country change bridge and repeat-window denominators. The notebook has eight successfully executed code cells. The workbook was recalculated, its country control and lookup tested, all five tabs visually reviewed, and the exported values independently checked. [Deliverable verification](reports/deliverable_validation.json) and [SQL suite evidence](reports/sql_suite_validation.json).

Native desktop Excel interactions were not executed. The separate Power Query recipe is not an embedded automatic refresh connection. No PivotTables, slicers, profit estimates, predictive churn model, deployed business system or measured campaign uplift are claimed.

## Explore further

- [Findings and recommended investigations](reports/findings.md)
- [Metric definitions and analytical choices](docs/methodology.md)
- [Data dictionary](docs/data-dictionary.md)
- [SQL catalog and business questions](docs/sql-catalog.md)
- [Excel instructions](docs/excel-guide.md)
- [Interview explanation, questions and resume bullets](docs/interview-guide.md)
- [Customer cohort heatmap](reports/cohorts.png)

## Source and license

Chen, D. (2015). [Online Retail](https://doi.org/10.24432/C5BW33). UCI Machine Learning Repository. Source and derived data use **CC BY 4.0**. Code and original documentation use **MIT**. [Dataset attribution and transformations](DATA_ATTRIBUTION.md).
