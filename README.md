# GWAM Data Lake Ingestion Automation

An executable starter implementation of the architecture in the parent [reference.md](../reference.md). It provides a Starlette API, a deterministic intake guard, and a GitHub Copilot SDK-powered sample agent with a skill manifest.

## Prerequisites

- Python 3.11 or newer
- A GitHub Copilot subscription and either a Copilot CLI login or `COPILOT_GITHUB_TOKEN` for live LLM requests

## Setup and run

1. Create and activate a virtual environment.
2. Install the project in editable mode with development dependencies: `pip install -e .[dev]`.
3. Copy `.env.example` to `.env` and set `COPILOT_GITHUB_TOKEN` if the Copilot CLI is not already authenticated.
4. Run the no-credential local demonstration: `gwam-demo --demo`.
5. Run a Copilot SDK request: `gwam-demo "Onboard a file source named claims_daily for the mim LOB"`.
6. Start the API: `uvicorn gwam_dl_ingestion_automation.server:app --reload --port 8000`.

Open `http://127.0.0.1:8000` for the local browser client. The **Data file ingestion** card accepts a CSV from the user’s computer, cleans and transforms it, and writes the resulting CSV to `ingested/` by default.

## Databricks workspace ingestion

The configured Databricks workspace is `db_ade` at `https://adb-7405609599161988.8.azuredatabricks.net`. A `/Workspace/...` destination uses the Workspace API. A Unity Catalog destination uses the Files API and must be a complete path in this format: `/Volumes/<catalog>/<schema>/<volume_name>/`. For example, `/Volumes/client_pilot/bronze/<volume_name>/`.

Set `DATABRICKS_TOKEN` using an organization-approved Databricks personal-access token or workload identity, then set `INGESTION_SINK=databricks`. Workspace-folder uploads need the **workspace** scope. Unity Catalog volume uploads need the **files** scope plus `USE CATALOG`, `USE SCHEMA`, and `WRITE VOLUME` privileges. Do not put the token in chat, source code, or Git. With no token, leave the sink as `local` and the browser demo remains fully usable.

The demo cleansing rules are: normalize headers to `snake_case`, trim text values, convert empty/whitespace-only cells to empty values, discard fully blank rows, and remove exact duplicate rows. The processed result is downloadable from the browser after a successful upload.

`GET /health` confirms service health. `POST /api/demo/intake` accepts JSON with `source_name`, `source_type`, and `lob`, then executes the deterministic demo intake flow. `POST /api/chat` accepts `{ "message": "ingest file samples/claims_daily.csv" }` for a local file-ingestion run; other messages use the Copilot SDK.

## Design mapping

- `app/flow_guard.py`: deterministic flow stage validation.
- `agents/`: agent manifests used to construct SDK custom agents.
- `skills/`: capability instructions included in the specialist agent prompt.
- `core/copilot_runtime.py`: session creation and event handling with `github-copilot-sdk`.
- `core/file_intake.py`: safe parser and deterministic file-intake plan for the standard data-dictionary CSV.
- `core/data_ingestion.py`: CSV cleansing, transformation, and swappable local-folder or Databricks Workspace sinks.
- `server.py`: Starlette entry point.

The sample is deliberately safe: it generates no database changes, starts no ADF pipeline, and creates no pull request. Those actions belong in later skills protected by explicit approval gates.
