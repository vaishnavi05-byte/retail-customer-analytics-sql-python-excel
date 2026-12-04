# Findings and recommended next steps

Reporting window: 1 December 2010 to 30 November 2011. Historical portfolio analysis.

## Sales and credits

The source has 541,909 rows. The reporting population retains 511,051 eligible merchandise lines. Positive sales total **GBP 9,655,544.63**, credit-note value totals **GBP 304,597.42**, and their difference is **GBP 9,350,947.21**. Credit value is **3.15%** of positive sales value. This is an event-period ratio: credits are not linked to original purchases and it is not a unit return probability.

The highest net-sales month is **2011-11**, at **GBP 1,432,731.70**. December 2011 is excluded because the file stops on 9 December. Comparing it with a full November would create a misleading decline.

## Customer concentration and repeat purchasing

The 430 customers in the largest-spend decile account for **60.51%** of identified-customer positive sales. Anonymous sales represent **14.58%** of all positive sales, so customer findings do not cover the entire revenue base.

**1,496 of 3,321 eligible customers (45.05%)** made another positive invoice on a later calendar date within 90 days of their first observed purchase. Customers without a complete follow-up window are excluded. First observed purchase is not proof of acquisition.

The descriptive inactivity rule identifies **108 customers** with at least 90 days since their last purchase and spend at or above the 75th percentile. They previously generated **GBP 442,570.72** in positive sales. Historical spend is not a forecast of recoverable revenue and inactivity is not proven churn.

## Decisions to investigate

1. Review credit-note reasons for product **23166**, which has a **95.13%** credit-value ratio among products meeting the GBP 1,000 and 10-invoice minimums. Check bulk adjustments and original invoices before changing product policy.
2. Propose a small, randomized reactivation pilot among the high-value inactive group. Use incremental net sales after contact cost and opt-outs as success measures. No uplift is claimed from this observational data.
3. Improve customer identification at checkout. GBP 1,407,708.41 in sales is outside customer-level analysis.
4. Protect high-value accounts with service review, while checking wholesale versus retail behavior. Revenue concentration alone does not measure profitability.

## Sensitivity and limitations

Exact duplicate-looking rows are retained because no line ID proves they are ingestion errors. Dropping repeated appearances would change net sales from GBP 9,350,947.21 to GBP 9,330,523.44. The largest positive invoice is GBP 77,183.60 (0.80% of positive sales). Review unusually large transactions rather than silently removing them.

Costs, delivery dates, marketing exposure, consent and linked return reasons are unavailable. Therefore the project does not estimate profit, delivery performance, causal promotion impact or predictive churn accuracy. Non-merchandise codes, nonpositive prices, zero quantities, positive cancellations and unmarked negative adjustments are outside the merchandise-sales definition. See `cleaning_audit.csv` for their separate counts and signed values.

## Reproduction evidence

SQL and pandas reconcile every country-month sales and credit total exactly in integer pence. The invoice-grain join and identified-customer totals reconcile independently. Tests cover classification, money rounding, time cutoffs, grain, cohort censoring and repeat-window boundaries. See `validation.json` for the current test result.

Source: Chen, D. (2015). Online Retail. UCI Machine Learning Repository. https://doi.org/10.24432/C5BW33. CC BY 4.0. Derived data is filtered, classified and aggregated as described above.
