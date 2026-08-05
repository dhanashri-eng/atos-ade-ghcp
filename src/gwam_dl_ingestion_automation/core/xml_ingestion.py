"""Secure XML-to-tabular ingestion adapter for the XML Ingestion agent."""

from pathlib import Path

from defusedxml import ElementTree

from gwam_dl_ingestion_automation.core.data_ingestion import (
    MAX_FILE_SIZE,
    DatabricksVolumeSink,
    DatabricksWorkspaceSink,
    IngestionResult,
    LocalFolderSink,
    ingest_tabular_records,
)


def _local_name(tag: str) -> str:
    return tag.rsplit("}", maxsplit=1)[-1]


def ingest_xml(
    filename: str,
    content: bytes,
    sink: LocalFolderSink | DatabricksWorkspaceSink | DatabricksVolumeSink | None = None,
) -> IngestionResult:
    """Parse a flat repeating-record XML document and ingest its cleansed tabular form."""
    safe_name = Path(filename).name
    if Path(safe_name).suffix.lower() != ".xml":
        raise ValueError("the XML Ingestion agent accepts .xml files only")
    if not content:
        raise ValueError("the uploaded XML file is empty")
    if len(content) > MAX_FILE_SIZE:
        raise ValueError("the uploaded XML file exceeds the 10 MB limit")
    try:
        root = ElementTree.fromstring(content)
    except ElementTree.ParseError as error:
        raise ValueError("the uploaded XML is not well formed") from error

    records = list(root)
    if not records:
        raise ValueError("the XML root must contain one or more repeating record elements")
    record_name = _local_name(records[0].tag)
    if any(_local_name(record.tag) != record_name for record in records):
        raise ValueError("the XML root must contain repeating record elements of the same type")

    field_names: list[str] = []
    parsed_records: list[dict[str, str]] = []
    for record in records:
        values: dict[str, str] = {}
        for field in list(record):
            if list(field):
                raise ValueError("nested XML fields are not supported by the MVP XML Ingestion agent")
            name = _local_name(field.tag)
            if name not in field_names:
                field_names.append(name)
            values[name] = field.text or ""
        parsed_records.append(values)
    if not field_names:
        raise ValueError("each XML record must contain one or more field elements")

    rows = [[record.get(field, "") for field in field_names] for record in parsed_records]
    return ingest_tabular_records(
        f"{Path(safe_name).stem}.csv", field_names, rows, content, sink=sink
    )
