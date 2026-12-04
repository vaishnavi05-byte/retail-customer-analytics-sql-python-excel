# Presenting this project

## A 60-second explanation

I analyzed a public retail dataset to investigate credit-note exposure and customer repeat purchasing. I built a Python cleaning pipeline, a SQLite analytical layer with invoice-grain views, and an Excel dashboard. I kept unknown customers in sales but excluded them from customer-level metrics. I also separated incomplete follow-up windows so recent customers did not look artificially inactive. SQL and pandas reconcile all country-month money totals exactly. The output supports product credit investigations and a proposed customer reactivation experiment, without claiming observed uplift or profit.

## Technical questions to practice

**Why use SQLite?** It makes the project runnable locally without a server or credentials, while supporting joins, CTEs, views, indexes and window functions. A production migration would use PostgreSQL or another managed warehouse and update date functions, data types, permissions and loading operations.

**How did you avoid inflated order counts?** I aggregated line events to invoice grain first. Frequency counts positive-sale invoices, not line records. A test with two products on one invoice proves that frequency stays one.

**Why integer pence?** Floating-point sums can drift. I use decimal arithmetic for line calculation and half-up rounding, then store and sum integer pence. Excel presentation divides by 100.

**Why retain duplicate-looking rows?** There is no unique source line-event ID. Removing identical rows could erase legitimate repeated entries. I flag them, keep them in the primary result, and report the sensitivity of removing later repeated appearances.

**Why not remove missing customer IDs?** That would remove valid sales and bias the headline totals. They remain in sales analysis. Customer concentration, RFM and cohorts explicitly use the identified subset.

**How do credits differ from returns?** The source labels C-prefixed invoices as cancellations. They have negative quantities, but are not linked to the original invoice or physical return reasons. I report credit value rather than a matched return probability.

**How did you handle partial periods?** December 2011 contains nine days. I excluded it from the twelve-month trend to avoid a misleading full-month comparison.

**How is 90-day repeat rate calculated?** It measures another positive invoice on a later date in the 90 days after first observed purchase. Only customers whose full window ends by 30 November 2011 enter the denominator. Same-day split invoices do not count.

**Are these acquisition cohorts?** No. They are first observed purchase cohorts. The data has no pre-period history, so many customers may be existing customers.

**Did you build a churn model?** No. The high-value inactivity segment is an explicit business rule based on recency and a monetary percentile. I would need a defined outcome, observation window, temporal validation and suitable features to train a predictive model.

**What Excel skills does it demonstrate?** Country-driven SUMIFS, guarded ratios, INDEX/MATCH, data validation, formatted filterable tables, conditional formatting, native chart binding, and a documented Power Query import recipe.

**What would you do next?** Ask for linked original invoices, credit reason codes, costs and consented customer-contact data. Investigate high credit exposure and propose a randomized reactivation pilot. Measure incremental results against a holdout.

## Resume bullets tied to the actual deliverables

- Built a Python and SQLite pipeline for 541,909 public retail records, with invoice-grain views, documented exclusions and exact SQL/pandas financial reconciliation.
- Used CTEs and window functions to analyze customer value, observed cohorts and complete 90-day repeat windows across 4,293 identified customers.
- Created a five-tab Excel workbook with a country selector, SUMIFS, INDEX/MATCH, conditional formatting and a native monthly sales chart; validated the analysis with 13 Python tests and executable SQL checks.

## Five hands-on exercises before an interview

1. Explain every condition in `sql/01_views.sql`, then reconcile the totals manually for a small invoice.
2. Run the concentration query and explain its numerator, denominator and tie break.
3. Change a fixture so a repeat occurs on day 91. Predict the result before running the tests.
4. Select Germany in Excel and verify one month's net sales against `monthly_country.csv`.
5. Explain why historical sales in an inactive group cannot be described as recovered revenue or confirmed business savings.

Report this as a portfolio project using public historical data. Only use skill claims you can reproduce and explain.
