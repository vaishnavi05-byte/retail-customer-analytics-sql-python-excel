# Retail SQL copilot

Ask a question about the UCI Online Retail snapshot. Open [the executive brief](executive-brief.html) in your browser and expand **View SQL** to inspect each calculation.

## Interactive analyst

From the repository root, use Python 3.12 in a virtual environment. Install the service, then optionally install the local language model. The model setup downloads a pinned quantized [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) tokenizer and CPU model, verifies their file sizes and SHA-256 hashes and caches them under the user's home directory. This configuration was tested on Windows x64. Inference runs locally.

```sh
python -m pip install -r copilot/requirements-service.txt
python -m pip install -r copilot/requirements-model.txt
python -m copilot.model_setup
python -m uvicorn copilot.api:app --host 127.0.0.1 --port 8765
```

Open [the dashboard](http://127.0.0.1:8765/) and choose **Ask analyst**. Ask “What share of sales came from the top 75 products?” or “Show the top 100 SKU share and 90-day repeat purchase rate”. [API docs](http://127.0.0.1:8765/docs) cover health, scope, analysis and the generated brief. POST a JSON body with a single question field to /api/analyse. The static-only dashboard has six reproducible examples.

The local model compares questions with labelled examples. The planner selects among ten analysis goals, can split two compatible questions and runs one or more of eight SQL templates on one read-only snapshot. A trend answer reconciles all twelve monthly totals against the annual total and the peak month. A retention answer checks eligibility against RFM segments. Unsupported questions can be declined and paraphrases can be misclassified. Check the measure and scope alongside each answer. The browser's filters are independent of this aggregate, all-market analysis. Without the model files the local assistant uses lexical matching and labels the engine accordingly.

MCP clients can connect to http://127.0.0.1:8765/mcp/ over streamable HTTP or run the environment's Python with arguments `-m copilot.mcp_server` from the repo root over stdio. Call retail_scope before retail_analyse. Both tools are read-only. Bind on loopback only. Authentication, rate limiting and external hosting are outside this local service.

```sh
python -m unittest copilot.test_copilot copilot.test_analyst copilot.test_service
python -m unittest discover -s tests -p "test_*.py"
python -m copilot.test_service
python -m copilot.export_examples
```

The third command above expects the HTTP service to be running. The final one regenerates the saved questions from approved SQL. The optional Gemini CLI below is separate from the local analyst.

## Lightweight CLI for five metrics

Use Python 3.10+ in this directory. The supplied retail.db contains only aggregate values. The original workbook and a model key are unnecessary for local use.

```sh
python -m pip install -r requirements.txt
python retail_copilot.py "What share of net sales came from the top 100 SKUs?"
python retail_copilot.py "What was the 90-day repeat purchase rate?"
python retail_copilot.py "How many high value customers were inactive?"
python retail_copilot.py "What were total net sales after credits?"
python retail_copilot.py "Which month had the highest net sales?"
python retail_copilot.py --report
python test_copilot.py -v
```

## What the numbers mean

- **Product concentration.** The leading 100 stock codes generated £2,950,583.74 of £9,350,947.21 in sales after credits (31.55%). Product ranking uses net pence descending and then stock code to break ties. Try top 10, 50 or 100. The default is 100 and the permitted range is 1 to 1,000.
- **Repeat purchases.** Of 3,321 customers with complete follow-up, 1,496 bought again on days 1–90 (45.05%). This is a weighted customer count across cohorts. A split transaction on the same date does not count.
- **Reactivation.** The 108 customers above the inactivity threshold had £442,570.72 in historical positive sales. The rule requires 90 or more days since the last purchase and at least the 75th spending percentile. Future revenue and offer effectiveness are unknown.
- **Period.** All markets, December 2010 through November 2011. The incomplete December 2011 is excluded. Net sales are eligible positive sales less credit notes issued during the period, before costs.

## How questions become SQL

The offline classifier uses inverse-document-frequency weights and cosine similarity on example questions, with explicit product terms and a bounded top-N parameter. It declines ambiguous matches. Check the metric in the answer before relying on a paraphrase. Questions must refer to one of the five full-period measures. Market filters, campaign lift, profit, forecasts and customer lookups are outside scope.

The optional Google Gemini route classifies the question into the same metric list using [structured output](https://ai.google.dev/gemini-api/docs/structured-output). If you have an active Gemini API key in your local GEMINI_API_KEY environment variable, substitute an available model ID for MODEL_ID below. Only the question, metric examples and instructions are sent to Google when you choose this flag. Keep private information out of the question. Local mode sends nothing.

```sh
python retail_copilot.py --gemini MODEL_ID "Which month had the highest net sales?"
```

A query template converts the selected metric into SQL. SQLGlot parses the statement and compares its abstract syntax tree with the approved SELECT for that metric. SQLite opens the aggregate database with mode=ro and query_only. Its authorizer permits only the required tables, SELECTs and SUM. Model text cannot become executable SQL. The test suite uses a simulated Gemini response. The included report was generated offline.

## Reproducing the snapshot in the full retail project

From the repository root, install both requirements files and follow the main README to rebuild data/processed/retail.sqlite. Then run:

```sh
python copilot/build_snapshot.py
python copilot/test_copilot.py -v
python copilot/retail_copilot.py --report
```

The export uses v_lines for product and monthly sales, sql/04_customer_rfm.sql for segments and sql/06_repeat_90_days.sql for cohorts. The script verifies the published totals before replacing the snapshot. The standalone download includes the aggregate snapshot and can answer questions without rebuilding it.

Data derived from [Chen, D. (2015), Online Retail, UCI](https://doi.org/10.24432/C5BW33), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Transformations include line classification, complete-month filtering, grouping, eligibility checks and integer-pence calculations. No endorsement is implied.
