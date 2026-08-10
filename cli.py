from __future__ import annotations

import argparse
import os
from pathlib import Path

from dotenv import load_dotenv

from agents.configuration_agent import ConfigurationAgent
from agents.databricks_job_agent import DatabricksJobAgent
from agents.databricks_sql_agent import DatabricksSqlAgent
from mdmf.configuration import load_prior_config, merge_request, save_config
from mdmf.models import IngestionRequest


ROOT = Path(__file__).parent


def parser() -> argparse.ArgumentParser:
    command_parser = argparse.ArgumentParser(description="Generate and run MDMF file-ingestion artifacts.")
    for name, required in [
        ("line-of-business", True), ("source-name", True), ("source-type", True),
        ("source-file-path-pattern", True), ("output-file-path-landing", True), ("file-type", True),
        ("batch", True), ("target-table-catalog", True), ("target-table-schema", True),
        ("target-table-name", True), ("load-type", True), ("watermark-column", False),
    ]:
        command_parser.add_argument(f"--{name}", required=required)
    command_parser.add_argument("--csv-file", required=True, nargs="+", help="One or more CSV files; each creates an object metadata row.")
    command_parser.add_argument("--output-directory", default="generated")
    command_parser.add_argument("--prior-config", default="config/prior_config.json")
    command_parser.add_argument("--job-config", default="config/databricks_job.json")
    command_parser.add_argument("--execute-sql", action="store_true")
    return command_parser


def main() -> None:
    load_dotenv(ROOT / ".env")
    args = parser().parse_args()
    request = IngestionRequest(
        line_of_business=args.line_of_business, source_name=args.source_name, source_type=args.source_type,
        source_file_path_pattern=args.source_file_path_pattern, output_file_path_landing=args.output_file_path_landing,
        file_type=args.file_type, batch=args.batch, target_table_catalog=args.target_table_catalog,
        target_table_schema=args.target_table_schema, target_table_name=args.target_table_name,
        load_type=args.load_type, watermark_column=args.watermark_column, csv_files=tuple(Path(path) for path in args.csv_file),
    )
    prior_path = ROOT / args.prior_config
    merged_config = merge_request(load_prior_config(prior_path), request)
    save_config(prior_path, merged_config)
    framework = merged_config.get("framework", {})
    catalog = framework.get("catalog", os.environ.get("MDMF_CATALOG", "autonomous_db_engineer"))
    schema = framework.get("schema", os.environ.get("MDMF_SCHEMA", "bronze"))
    output_directory = ROOT / args.output_directory
    sql_files = ConfigurationAgent().run(request, output_directory, catalog, schema)
    if args.execute_sql:
        DatabricksSqlAgent().run(sql_files)
        job_run_id = DatabricksJobAgent(ROOT / args.job_config).run(request.source_name)
        print(f"Triggered Databricks job run: {job_run_id}")
    print("Generated SQL files:")
    print("\n".join(str(path) for path in sql_files))


if __name__ == "__main__":
    main()
