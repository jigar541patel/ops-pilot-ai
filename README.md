# OpsPilot AI

**How much revenue did a stock write-off cost us?** A line with quantity −4 and unit price 0 records zero sales impact. The inventory loss could still matter, but this ledger has no cost data to price it.

OpsPilot separates those questions using an auditable Excel pipeline, SQL analytics and a local document assistant.

![Animated audit summary showing 1,067,371 rows, 34,335 repeat occurrences and 1,088 matching invoices](docs/audit.gif)

### What the audit found

A dry run on [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) by Daqing Chen processed **1,067,371 lines**. The animation summarizes that run.

| Finding | Engineering decision |
| --- | --- |
| 34,335 exact repeat occurrences | Keep repeated lines because the source has no unique line ID. |
| 1,088 invoices appeared on both sheets and matched line for line | Report the overlap. Totals under the default KEEP_ALL policy include both copies. |
| 243,007 rows lacked a customer ID | Preserve sales amounts and flag the gap in customer analysis. |

### Explore the source

- [Ingestion](backend/ingestion/ingestion_pipeline.py) tracks worksheet and row provenance, classifies transactions and writes a JSON audit report.
- [Analytics](backend/analytics/service.py) exposes SQLAlchemy queries for revenue, customers, products, countries and trends. Use a SELECT-only database role for analysis.
- [Document Q&A](backend/rag/rag_service.py) retrieves PDF excerpts from ChromaDB and asks local Qwen for an answer with page references. The [Streamlit prototype](frontend/app.py) uses document search only. SQL and chat are separate, and citations still need human review.

### Try it locally

Use Python 3.12. The default tests use fixtures and require no workbook, database or model server.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

For the full audit, download the UCI workbook separately and run from the repository root.

```bash
python -m backend.ingestion.ingestion_pipeline --dry-run --source-file data/raw/online_retail_II.xlsx
```

Inspect the generated JSON under `data/reports/`. Leave KEEP_ALL enabled. The experimental removal policy can discard valid lines on multi-line invoices.

For document search, start Ollama locally, put a non-sensitive test PDF at `documents/inventory_and_operations_guidelines.pdf`, then run these commands.

```bash
ollama pull nomic-embed-text
ollama pull qwen3:1.7b
python -m backend.rag.vector_store
python -m streamlit run frontend/app.py --server.address 127.0.0.1
```

### Scope and privacy

This is a local development snapshot. Keep the app off the public internet. Model responses can be wrong and uploaded content can contain misleading instructions. Use sample data only.

For optional database checks, copy `.env.example` to `.env`, supply local credentials for a populated test database and run `RUN_DB_TESTS=1 python -m pytest`. Source data, generated reports, embeddings and credentials are excluded from this repository.
