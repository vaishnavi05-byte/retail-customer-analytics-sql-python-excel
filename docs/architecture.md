# Architecture and data flow

The project is a local analytical workflow with published report artifacts. It uses a Python preparation layer, a SQLite analytical layer, and Excel/notebook outputs.

## Components and ownership

| Component | Responsibility | Authoritative output |
| --- | --- | --- |
| Source downloader | Download unchanged UCI input and verify its expected hash | Original workbook and source manifest |
| Python preparation | Validate the schema, normalize identifiers, classify events and calculate integer pence | Prepared records loaded into SQLite |
| SQL schema and views | Persist source grain and define eligible line, invoice and customer populations | SQLite table and views |
| Analytical SQL | Compute trends, customer measures, cohorts, baskets and source contracts | Country/month, customer, product and cohort report results |
| Python reconciliation | Independently aggregate monetary totals and compare them with SQL | Exact country-month agreement and saved metrics |
| Notebook builder | Execute the explanatory analysis cells and save their actual outputs | Executed notebook |
| Workbook builder | Convert analytical exports to typed Excel inputs, formulas, tables and chart | XLSX and calculation/visual verification |
| GitHub Actions | Rebuild the analysis from the verified original source and run the checks | Workflow result and evidence artifact |

## Source and money contract

The eight source fields are checked before preparation. Required identifiers, timestamps, country, quantity and price cannot be missing. Customer ID and description can be missing; their treatment is explicit. Quantities must be integers.

Each line amount is calculated with Decimal arithmetic and half-up rounding to integer GBP pence. SQL sums integers. Display values divide by 100 at the reporting boundary. The source workbook hash is pinned; a different workbook requires review before its findings can replace the published snapshot.

## Data grain

```mermaid
flowchart TD
    A[Original spreadsheet rows] --> B[classified_lines: one row per original line]
    B --> C[v_lines: eligible events inside the reporting window]
    C --> D[v_invoices: one record per invoice]
    D --> E[v_customer_value: one identified positive-purchase customer]
    C --> F[Product and calendar analysis]
    D --> G[Country totals and invoice-based measures]
    E --> H[Customer segments and first-observed cohorts]
```

`classified_lines.source_row` is the primary key. It identifies the original Excel row, not an inferred purchase event. Invoice, customer/date and country/date indexes support the main lookups.

The invoice view sums sales and credits before customer analysis. It retains the earliest and latest line timestamps. Consistency checks verify that one invoice does not map to multiple customer keys, countries or reporting months. No synthetic customer or product dimension is invented for the dataset.

## Reporting boundaries

The source runs through 9 December 2011, but the analysis uses `[2010-12-01, 2011-12-01)`. This excludes the last incomplete month from full-month comparisons. All source rows remain available in the local classified table and its quality profile.

Missing customer IDs remain NULL. Their positive sales and credits remain in financial reporting. Customer value and cohort measures use only identified customers with a positive purchase. Credit-only known customers can appear in the separate credit-exposure investigation.

Repeated source appearances remain in the primary result. Their later appearances are flagged, enabling a disclosed sensitivity without silently changing the main population.

## Analysis and presentation dependencies

Core SQL results are written to `data/processed/`. Extended report results are written to `data/processed/sql_suite/`. `reports/metrics.json` holds headline values and sensitivity controls; `workbook_input.json` supplies the snapshot used by the Excel authoring source.

The Excel Overview and Monthly views depend on the country-month Inputs records. Customer and cohort tabs use their own global analytical snapshots. Changing the Overview country does not filter those global views. The workbook's country control, customer lookup and formulas are live within the delivered snapshot; replacing the monthly input alone does not refresh the customer/cohort snapshots.

The notebook queries the rebuilt SQLite views. Its source builder executes each code cell and captures stdout before writing the notebook, rather than inventing displayed results.

## Validation boundaries

- Python fixtures check event classification, rounding, duplicates, missing IDs, time bounds, invoice grain, timestamp spans and repeat/cohort boundaries.
- SQL contracts check the actual source population, required keys, types, dates, invoice consistency and independent customer/invoice aggregations.
- SQL fixtures check 28 boundary expectations and return only failures.
- Cross-report checks compare daily and monthly totals, customer mix totals, complete-repeat denominators, basket measure bounds and country-bridge residuals.
- Workbook checks recalculate the results, change controls, test a new input row and missing lookup, restore original inputs, and render all five tabs.
- Saved-file verification checks exported values against SQL, formula-error cells, chart bindings, tables, controls and notebook outputs.

Checks are terminal evidence. Business calculations and dashboard results do not read audit pass/fail outputs as their calculation inputs. Native desktop Excel interactions and Power Query refresh have not been executed.

## Rebuild and distribution

The pipeline replaces only its own generated `data/processed/retail.sqlite` database. Raw source files, local database files, virtual environments, credentials and dependency directories are excluded from Git. Published files include the analytical CSVs, notebook, workbook, screenshots and documentation.

The Python rebuild does not silently regenerate the XLSX. Programmatic workbook regeneration uses `excel/build_workbook.mjs` in an environment that supplies `@oai/artifact-tool`. Manual Excel refresh is documented separately. A reporting-period change requires coordinated changes to SQL, Python constants, tests and workbook assumptions.

See the [methodology](methodology.md), [data dictionary](data-dictionary.md), [SQL catalog](sql-catalog.md) and [Excel guide](excel-guide.md) for the corresponding definitions and execution instructions.
