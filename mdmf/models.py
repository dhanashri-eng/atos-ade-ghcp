from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class IngestionRequest:
    line_of_business: str
    source_name: str
    source_type: str
    source_file_path_pattern: str
    output_file_path_landing: str
    file_type: str
    batch: str
    target_table_catalog: str
    target_table_schema: str
    target_table_name: str
    load_type: str
    watermark_column: str | None
    csv_files: tuple[Path, ...]

    def as_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["csv_files"] = [str(csv_file) for csv_file in self.csv_files]
        return data
