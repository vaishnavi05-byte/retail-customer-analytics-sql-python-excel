# Interactive browser dashboard

Vercel-ready browser edition; production URL is added after the first deployment.

The browser edition is a public historical-snapshot dashboard. It runs entirely in the visitor's browser and needs no account, Power BI installation or Excel license. The native report remains available for download.

## Explore

Use the navigation to switch analyses. Dashboard filters recalculate metrics, charts and evidence tables. Chart bars set the corresponding filter. Tables support search, sorting, pagination, record inspection where applicable and CSV export of all matching rows. Copy view link preserves the view and dashboard filters.

December 2010–November 2011. The partial final source month is excluded. Overview filters scope country-month sales; customer and cohort views intentionally use global known customers. No names or contact information are included.

## Reproduce and host

```bash
python scripts/build_web_data.py
python -m http.server 8010 --directory web
```

Open http://localhost:8010. The exporter reads the existing analytical CSV files, verifies full-population totals, preserves monetary inputs as integer minor units and records the input SHA-256 with canonical LF newlines in `web/data.json`.

Deploy on Vercel by importing this repository, selecting the `main` production branch, choosing **Other** as the framework preset, and leaving the repository root as the root directory. The tracked `vercel.json` serves only `web/` and skips installation and building. No environment variables or database are required.

Alternatively, `web/` can be deployed as a standalone static directory with Vercel Drop. Source stays in GitHub; a Git-connected Vercel project automatically deploys later pushes. Before deploying after a data refresh, regenerate `web/data.json` with the command above.

The browser edition contains selected analytical workflows. It does not reproduce the native report's full authoring environment or claim a live database connection. See the About the analysis view for metric definitions and scope.
