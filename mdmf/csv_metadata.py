from __future__ import annotations

import csv
from pathlib import Path


def read_csv_metadata(csv_file: Path) -> dict[str, object]:
    """Read CSV columns and delimiter, optionally enriching columns with data types."""
    with csv_file.open(newline="", encoding="utf-8-sig") as input_file:
        sample = input_file.read(4096)
        input_file.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(input_file, dialect=dialect)
        if not reader.fieldnames:
            raise ValueError("The input CSV must have a header row.")
        headers = [header.strip() for header in reader.fieldnames]
        if {"column_name", "data_type"}.issubset(headers):
            columns = [
                {"name": row["column_name"].strip(), "data_type": row["data_type"].strip()}
                for row in reader
                if row.get("column_name")
            ]
        else:
            columns = [{"name": header, "data_type": "STRING"} for header in headers]
    delimiter = "\\t" if dialect.delimiter == "\t" else dialect.delimiter
    return {"object_name": csv_file.stem, "delimiter": delimiter, "columns": columns}
