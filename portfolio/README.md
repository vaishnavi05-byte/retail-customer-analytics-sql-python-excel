# Four analytics projects, one question interface

[Retail sales](https://retail-customer-studio.vercel.app/?view=concentration&n=500&pin=100) · [Procurement](https://retail-customer-studio.vercel.app/pharma/) · [Readmissions](https://retail-customer-studio.vercel.app/hospital/) · [Delivery](https://olist-operations-studio.vercel.app/?view=priority)

Use **Ask analyst** to inspect the data behind an answer. The public API is the read-only function in [api/analyst.py](../api/analyst.py). MiniLM matches natural language to supported analytical tasks. The code runs aggregate calculations and returns the evidence, scope and caveats. Short or ambiguous questions may select an unintended analysis. Check the stated population. There is no chat memory or external model provider. Please use public business questions without personal data.

## Try the public service

GET /api/analyst?project=retail lists example questions. POST to the same endpoint with JSON `{"question":"What share of revenue came from the top 75 products?"}`. The project parameter also accepts delivery, pharma and hospital. GET /api/analyst?project=retail&report=1 generates an HTML brief.

The retail analysis uses the [read-only SQL copilot](../copilot). The other three analyses use the aggregate snapshots in data/. Their corresponding repositories contain the builders, data lineage and source-parity tests for [Olist](https://github.com/vaishnavi05-byte/ecommerce-sales-analysis/tree/main/analyst), [CMS price monitoring](https://github.com/vaishnavi05-byte/pharma-price-review/tree/main/analyst) and [hospital readmissions](https://github.com/vaishnavi05-byte/hospital-readmission-analysis/tree/main/analyst). The nested procurement and hospital browser reports mirror those projects. The server runs the [pinned MiniLM model](model) on its own CPU.

## Run locally

Use Python 3.12. Clone the retail and delivery repositories into sibling folders, keeping the delivery folder named ecommerce-sales-analysis. The other two web reports are included here. From the retail repository root run the following in a virtual environment.

```sh
python -m pip install -r api/requirements.txt -r copilot/requirements-service.txt
python -m unittest discover -s portfolio/tests
cd portfolio
python launch.py
```

The local server at http://127.0.0.1:8787 exposes two read-only MCP tools under /mcp/. Use project_scope to inspect a project and analyse_project to ask a question. Run `python tests/live_mcp.py` against the running local server. The public deployment only exposes the dashboard question interface and retail brief. Local MCP, development tools, raw datasets, model files and database files are outside the public web directory.
