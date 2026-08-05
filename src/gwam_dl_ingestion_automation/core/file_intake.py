"""Safe, deterministic parsing for the standard file-ingestion data dictionary."""

import csv
from dataclasses import asdict, dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
ALLOWED_ROOTS = (PROJECT_ROOT / "samples", PROJECT_ROOT / "uploads")
REQUIRED_HEADERS = ("column_name", "data_type", "nullable", "description")


@dataclass(frozen=True)
class FileIngestionPlan:
    source_file: str
    column_count: int
    columns: list[dict[str, str]]
    next_stage: str = "awaiting_generation"
    side_effects: bool = False

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _resolve_allowed_file(raw_path: str) -> Path:
    candidate = (PROJECT_ROOT / raw_path).resolve()
    if not any(candidate.is_relative_to(root.resolve()) for root in ALLOWED_ROOTS):
        raise ValueError("file path must be located under samples/ or uploads/")
    if candidate.suffix.lower() != ".csv":
        raise ValueError("the starter file-ingestion agent accepts standard .csv data dictionaries only")
    if not candidate.is_file():
        raise ValueError("the requested data dictionary file does not exist")
    if candidate.stat().st_size > 10 * 1024 * 1024:
        raise ValueError("data dictionary file exceeds the 10 MB limit")
    return candidate


def build_file_ingestion_plan(raw_path: str) -> FileIngestionPlan:
    """Validate a standard CSV and produce a no-side-effect ingestion plan."""
    path = _resolve_allowed_file(raw_path)
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = tuple(reader.fieldnames or ())
        missing = [header for header in REQUIRED_HEADERS if header not in headers]
        if missing:
            raise ValueError(f"standard data dictionary is missing required header(s): {', '.join(missing)}")
        columns = [
            {header: (row.get(header) or "").strip() for header in REQUIRED_HEADERS}
            for row in reader
        ]
    if not columns:
        raise ValueError("standard data dictionary must contain at least one column row")
    if any(not row["column_name"] or not row["data_type"] for row in columns):
        raise ValueError("each column row requires column_name and data_type")
    return FileIngestionPlan(
        source_file=path.relative_to(PROJECT_ROOT).as_posix(),
        column_count=len(columns),
        columns=columns,
    )
