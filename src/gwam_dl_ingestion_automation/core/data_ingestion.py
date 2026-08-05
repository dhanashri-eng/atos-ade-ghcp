"""Local CSV cleansing and ingestion sink, designed for later ADLS replacement."""

import csv
import io
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[3]
UPLOAD_ROOT = PROJECT_ROOT / "uploads"
INGESTED_ROOT = PROJECT_ROOT / "ingested"
MAX_FILE_SIZE = 10 * 1024 * 1024
DEFAULT_DATABRICKS_HOST = "https://adb-7405609599161988.8.azuredatabricks.net"
DEFAULT_DATABRICKS_WORKSPACE_FOLDER = "/Workspace/AgenticAI_Ingestion_Dhanashri"

load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class IngestionResult:
    ingestion_id: str
    original_filename: str
    output_filename: str
    input_rows: int
    output_rows: int
    blank_rows_removed: int
    duplicate_rows_removed: int
    headers: list[str]
    output_location: str
    sink: str = "local-folder"

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _safe_filename(filename: str) -> str:
    name = Path(filename).name
    if not name or name in {".", ".."}:
        raise ValueError("a valid filename is required")
    if Path(name).suffix.lower() != ".csv":
        raise ValueError("the demo currently accepts CSV files only")
    return name


def _normalize_header(value: str, index: int) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")
    return normalized or f"column_{index + 1}"


def _unique_headers(headers: list[str]) -> list[str]:
    counts: dict[str, int] = {}
    result: list[str] = []
    for index, header in enumerate(headers):
        base = _normalize_header(header, index)
        counts[base] = counts.get(base, 0) + 1
        result.append(base if counts[base] == 1 else f"{base}_{counts[base]}")
    return result


class LocalFolderSink:
    """Persists transformed records locally; replace with an ADLS implementation later."""

    name = "local-folder"

    def write(self, filename: str, headers: list[str], rows: list[list[str]]) -> str:
        INGESTED_ROOT.mkdir(parents=True, exist_ok=True)
        destination = INGESTED_ROOT / filename
        with destination.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(headers)
            writer.writerows(rows)
        return str(destination)


class DatabricksWorkspaceSink:
    """Uploads cleansed files to a Databricks Workspace folder using the official SDK."""

    name = "databricks-workspace"

    def __init__(self, host: str | None = None, workspace_folder: str | None = None) -> None:
        self.host = host or os.getenv("DATABRICKS_HOST", DEFAULT_DATABRICKS_HOST)
        self.workspace_folder = (workspace_folder or os.getenv(
            "DATABRICKS_WORKSPACE_FOLDER", DEFAULT_DATABRICKS_WORKSPACE_FOLDER
        )).rstrip("/")

    def write(self, filename: str, headers: list[str], rows: list[list[str]]) -> str:
        token = os.getenv("DATABRICKS_TOKEN")
        if not token:
            raise ValueError("DATABRICKS_TOKEN is required when INGESTION_SINK=databricks")

        from databricks.sdk import WorkspaceClient
        from databricks.sdk.errors import PermissionDenied
        from databricks.sdk.service.workspace import ImportFormat

        destination = f"{self.workspace_folder}/{Path(filename).name}"
        content_lines = [",".join(_csv_escape(value) for value in headers)]
        content_lines.extend(",".join(_csv_escape(value) for value in row) for row in rows)
        client = WorkspaceClient(host=self.host, token=token)
        try:
            client.workspace.mkdirs(self.workspace_folder)
            client.workspace.upload(
                destination,
                ("\n".join(content_lines) + "\n").encode("utf-8"),
                format=ImportFormat.RAW,
                overwrite=True,
            )
        except PermissionDenied as error:
            raise ValueError(
                "Databricks denied the upload. Use a token with the workspace scope and "
                "write permission for /Workspace/AgenticAI_Ingestion_Dhanashri."
            ) from error
        return destination


class DatabricksVolumeSink:
    """Uploads cleansed files to a Unity Catalog volume through the Files API."""

    name = "databricks-volume"

    def __init__(self, host: str | None = None, volume_folder: str | None = None) -> None:
        self.host = host or os.getenv("DATABRICKS_HOST", DEFAULT_DATABRICKS_HOST)
        self.volume_folder = (volume_folder or os.getenv("DATABRICKS_INGESTION_FOLDER", "")).rstrip("/")
        path_parts = [part for part in self.volume_folder.split("/") if part]
        if len(path_parts) < 4 or path_parts[0] != "Volumes":
            raise ValueError(
                "DATABRICKS_INGESTION_FOLDER must include catalog, schema, and volume name; "
                "for example /Volumes/client_pilot/bronze/<volume_name>."
            )

    def write(self, filename: str, headers: list[str], rows: list[list[str]]) -> str:
        token = os.getenv("DATABRICKS_TOKEN")
        if not token:
            raise ValueError("DATABRICKS_TOKEN is required when INGESTION_SINK=databricks")

        from databricks.sdk import WorkspaceClient
        from databricks.sdk.errors import PermissionDenied

        destination = f"{self.volume_folder}/{Path(filename).name}"
        client = WorkspaceClient(host=self.host, token=token)
        try:
            client.files.upload(destination, io.BytesIO(_csv_bytes(headers, rows)), overwrite=True)
        except PermissionDenied as error:
            raise ValueError(
                "Databricks denied the volume upload. Use a token with the files scope, then grant "
                "USE CATALOG on client_pilot, USE SCHEMA on bronze, and WRITE VOLUME on the selected volume."
            ) from error
        return destination


def _csv_escape(value: str) -> str:
    """Render one CSV value for the SDK upload payload."""
    if any(character in value for character in (",", '"', "\n", "\r")):
        return '"' + value.replace('"', '""') + '"'
    return value


def _csv_bytes(headers: list[str], rows: list[list[str]]) -> bytes:
    """Create a UTF-8 CSV payload without depending on a local staging file."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def configured_sink() -> LocalFolderSink | DatabricksWorkspaceSink | DatabricksVolumeSink:
    """Resolve the configured output destination without hard-coding credentials."""
    sink_name = os.getenv("INGESTION_SINK", "local").strip().lower()
    if sink_name == "databricks":
        ingestion_folder = os.getenv("DATABRICKS_INGESTION_FOLDER", "")
        if ingestion_folder.startswith("/Volumes/"):
            return DatabricksVolumeSink(volume_folder=ingestion_folder)
        return DatabricksWorkspaceSink()
    if sink_name == "local":
        return LocalFolderSink()
    raise ValueError("INGESTION_SINK must be local or databricks")


def ingest_csv(
    filename: str,
    content: bytes,
    sink: LocalFolderSink | DatabricksWorkspaceSink | DatabricksVolumeSink | None = None,
) -> IngestionResult:
    """Store, cleanse, transform, and ingest a user-provided CSV without external dependencies."""
    safe_name = _safe_filename(filename)
    if not content:
        raise ValueError("the uploaded file is empty")
    if len(content) > MAX_FILE_SIZE:
        raise ValueError("the uploaded file exceeds the 10 MB limit")

    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError("the uploaded file must be UTF-8 encoded") from error

    rows = list(csv.reader(text.splitlines()))
    if not rows:
        raise ValueError("the uploaded CSV has no header row")
    headers = _unique_headers(rows[0])
    if not any(headers):
        raise ValueError("the uploaded CSV must contain at least one header")

    return ingest_tabular_records(safe_name, headers, rows[1:], content, sink=sink)


def ingest_tabular_records(
    filename: str,
    headers: list[str],
    raw_rows: list[list[str]],
    source_content: bytes,
    sink: LocalFolderSink | DatabricksWorkspaceSink | DatabricksVolumeSink | None = None,
) -> IngestionResult:
    """Clean, de-duplicate, and ingest rows supplied by CSV or XML adapters."""
    safe_name = _safe_filename(filename)
    normalized_headers = _unique_headers(headers)
    if not any(normalized_headers):
        raise ValueError("the uploaded source must contain at least one header")

    cleaned_rows: list[list[str]] = []
    seen: set[tuple[str, ...]] = set()
    blank_rows_removed = 0
    duplicate_rows_removed = 0
    for raw_row in raw_rows:
        values = [(raw_row[index].strip() if index < len(raw_row) else "") for index in range(len(normalized_headers))]
        if not any(values):
            blank_rows_removed += 1
            continue
        record = tuple(values)
        if record in seen:
            duplicate_rows_removed += 1
            continue
        seen.add(record)
        cleaned_rows.append(values)

    ingestion_id = uuid4().hex[:12]
    output_filename = f"{Path(safe_name).stem}_clean_{ingestion_id}.csv"
    UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    (UPLOAD_ROOT / f"{ingestion_id}_{safe_name}").write_bytes(source_content)
    resolved_sink = sink or configured_sink()
    output_location = resolved_sink.write(output_filename, normalized_headers, cleaned_rows)
    return IngestionResult(
        ingestion_id=ingestion_id,
        original_filename=safe_name,
        output_filename=output_filename,
        input_rows=len(raw_rows),
        output_rows=len(cleaned_rows),
        blank_rows_removed=blank_rows_removed,
        duplicate_rows_removed=duplicate_rows_removed,
        headers=normalized_headers,
        output_location=output_location,
        sink=resolved_sink.name,
    )


def get_ingested_file(filename: str) -> Path:
    candidate = (INGESTED_ROOT / Path(filename).name).resolve()
    if not candidate.is_relative_to(INGESTED_ROOT.resolve()) or not candidate.is_file():
        raise FileNotFoundError(filename)
    return candidate
