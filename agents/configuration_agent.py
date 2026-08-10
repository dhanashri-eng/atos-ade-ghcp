from __future__ import annotations

import secrets
import string
from pathlib import Path

from mdmf.csv_metadata import read_csv_metadata
from mdmf.models import IngestionRequest
from mdmf.sql import write_sql_files


class ConfigurationAgent:
    """Creates the five MDMF registry scripts from request and CSV metadata."""

    @staticmethod
    def output_folder(output_directory: Path, source_name: str) -> Path:
        alphabet = string.ascii_uppercase + string.digits
        while True:
            suffix = "".join(secrets.choice(alphabet) for _ in range(5))
            folder = output_directory / f"{source_name}_{suffix}"
            if not folder.exists():
                return folder

    def run(self, request: IngestionRequest, output_directory: Path, catalog: str, schema: str) -> list[Path]:
        source_id = secrets.randbelow(9_000_000_000) + 1_000_000_000
        trigger_id = secrets.randbelow(9_000_000_000) + 1_000_000_000
        metadata_ids = [secrets.randbelow(9_000_000_000) + 1_000_000_000 for _ in request.csv_files]
        config_ids = [secrets.randbelow(9_000_000_000) + 1_000_000_000 for _ in request.csv_files]
        watermark_id = secrets.randbelow(9_000_000_000) + 1_000_000_000
        objects = [
            {"metadata_id": metadata_id, **read_csv_metadata(csv_file)}
            for metadata_id, csv_file in zip(metadata_ids, request.csv_files, strict=True)
        ]
        run_directory = self.output_folder(output_directory, request.source_name)
        return write_sql_files(
            run_directory, request, catalog, schema, source_id, trigger_id, config_ids, watermark_id, objects
        )
