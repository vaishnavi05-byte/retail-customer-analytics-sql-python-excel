# Retail decisions and evidence

Open **Sales Growth RCA**, select United Kingdom, and compare June–August 2011 with September–November 2011. Net merchandise sales increased GBP 1,279,638.95 (74.20%). Invoice volume contributed GBP 911,388.52, average positive invoice value contributed GBP 403,295.51, and additional credit notes offset GBP 35,045.08. The sum reconciles to the penny. The accounting bridge uses country-level effects, a separate line for positive sales without a baseline invoice population, and an N/A growth rate when baseline net sales are nonpositive. Review the [saved SQLite bridge](../sql/14_country_sales_bridge.sql) alongside the dashboard. Credit notes are period events. The sales decomposition measures accounting effects and establishes no campaign attribution.

Open **Customer priorities** to review 4,293 known purchasing customers and the 108 who met the high-value inactive rule. The top 430 contributed 60.51% of identified positive sales. Customers with complete 90-day follow-up after a first observed purchase repeated at 45.05% (1,496 of 3,321). Anonymous sales remain in the financial view. The inactive list uses ranked review references. A randomized holdout with incremental net sales after contact costs would measure a proposed intervention.

## Repeat purchase intelligence

The model ranks customers already observed at the cutoff based on positive-invoice timing, frequency, spend and basket size. Features require the last invoice line to precede the cutoff. A label requires a positive invoice starting during the next 90 days, including the cutoff and excluding the ending instant. The chronological cutoffs are March 1 (train), June 1 (validation) and September 1, 2011 (test). Model choice uses validation average precision. The classification threshold maximizes validation F1. The experiment estimates historical propensity for known customers and does not measure incremental campaign impact. Decile summaries include observed frequency and average predicted probability. The [versioned report](../reports/repeat_purchase_model.json) records split counts, average precision, the simple recency-frequency benchmark, lift, ROC AUC, calibration and the confusion matrix. The public report contains aggregate metrics.

The held-out logistic regression scored 0.805 average precision versus 0.763 for the recency-frequency rule and 56.10% repeat prevalence across 3,314 known customers. The highest-scoring decile repeated at 95.18%, or 1.70× overall prevalence. The validation-selected threshold of 45% gave 67.28% precision and 78.21% recall on the holdout.

## Reproduce

```bash
python -m pip install -r requirements.txt -r requirements-ml.txt
python scripts/download_data.py
python scripts/pipeline.py
python scripts/run_sql_suite.py
python -m unittest discover -s tests -v
python scripts/repeat_model.py
python scripts/build_web_data.py
node tests/analysis_checks.cjs
python -m http.server 8000 --directory web
```

The browser combines the existing month-country, cohort and RFM snapshot with exact customer and repeat aggregates. The Excel workbook and its native download remain available. In an interview, reproduce the UK bridge and describe how the randomized pilot would answer a different question from the propensity model.

[Desktop preview](images/decision-view-desktop.png) · [Mobile preview](images/decision-view-mobile.png)
