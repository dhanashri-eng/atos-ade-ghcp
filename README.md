# MDMF Ingestion File

A skill-oriented metadata-driven configuration generator. It reads a CSV schema and a user request, preserves prior source configurations in JSON, produces five MDMF SQL registry scripts, and optionally executes them in Databricks.

## Setup

1. Create a virtual environment and install dependencies: `pip install -r requirements.txt`.
2. Copy `.env.example` to `.env` and set the three Databricks connection values only when executing SQL.
3. Supply a CSV. For inferred metadata, use normal CSV headers. For explicit metadata, use `column_name,data_type` as its two headers.

## Generate artifacts

```powershell
python cli.py --line-of-business Insurance --source-name claims --source-type SFTP --source-file-path-pattern "/Volumes/main/raw/input/claims*.csv" --output-file-path-landing "/Volumes/main/bronze/landing" --file-type csv --batch daily --target-table-catalog main --target-table-schema bronze --target-table-name claims --load-type append --watermark-column updated_at --csv-file .\examples\claims.csv
```

Use `--execute-sql` to run only the five registry scripts created by the current run through the configured SQL HTTP path. Each run writes its files to `generated/<source_name>_<5-character-alphanumeric-id>/`.

The `.env` file contains only these connection values:

```env
DATABRICKS_SERVER_HOSTNAME=adb-<workspace-id>.<region>.azuredatabricks.net
DATABRICKS_HTTP_PATH=/sql/protocolv1/o/<workspace-id>/<warehouse-id>
DATABRICKS_TOKEN=<personal-access-token>
```

## Skills

The application contains two agents with instruction files under `skills/`: configuration generation and Databricks SQL execution.
