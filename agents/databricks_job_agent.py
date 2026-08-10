from __future__ import annotations

import json
from pathlib import Path

from databricks_utils.connection import workspace_connection_settings


class DatabricksJobAgent:
    """Triggers the configured Databricks job after registry SQL has completed."""

    def __init__(self, configuration_file: Path) -> None:
        self.configuration_file = configuration_file

    def job_id(self) -> int:
        with self.configuration_file.open(encoding="utf-8") as config_file:
            configuration = json.load(config_file)
        job_id = configuration.get("databricks_job_id")
        if not isinstance(job_id, int) or job_id <= 0:
            raise ValueError(
                f"Set a positive integer databricks_job_id in {self.configuration_file}."
            )
        return job_id

    def run(self, source_name: str) -> int:
        from databricks.sdk import WorkspaceClient

        workspace = WorkspaceClient(**workspace_connection_settings())
        run = workspace.jobs.run_now(
            job_id=self.job_id(), job_parameters={"source_name": source_name}
        )
        return run.run_id