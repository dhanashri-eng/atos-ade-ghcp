"""Config generation, validation, and Databricks notebook creation for ingestion prompts."""

import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
GENERATED_CONFIGS_ROOT = PROJECT_ROOT / "generated_configs"
GENERATED_NOTEBOOKS_ROOT = PROJECT_ROOT / "generated_notebooks"
GENERATED_CONFIGS_ROOT.mkdir(parents=True, exist_ok=True)
GENERATED_NOTEBOOKS_ROOT.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class IngestionGenerationResult:
    source_type: str
    source_name: str
    lob: str
    config: dict[str, object]
    config_filename: str
    notebook_filename: str

    def to_dict(self) -> dict[str, object]:
        result = asdict(self)
        result["config_url"] = f"/api/configs/{self.config_filename}"
        result["notebook_url"] = f"/api/notebooks/{self.notebook_filename}"
        return result


def build_ingestion_request(message: str, source_type: str | None = None) -> IngestionGenerationResult:
    source_type = _normalize_source_type(source_type, message)
    source_name = _extract_source_name(message, source_type)
    lob = _extract_lob(message)
    config = {
        "source_type": source_type,
        "source_name": source_name,
        "lob": lob,
        "description": _extract_description(message, source_type),
        "metadata": {
            "prompt": message.strip(),
            "generated_at": datetime.utcnow().isoformat() + "Z",
        },
    }

    if source_type == "file":
        config.update(_build_file_config(message))
    elif source_type == "xml":
        config.update(_build_xml_config(message))
    elif source_type == "database":
        config.update(_build_database_config(message))
    elif source_type == "api":
        config.update(_build_api_config(message))

    _validate_ingestion_config(config)
    return _write_artifacts(config)


def _normalize_source_type(source_type: str | None, message: str) -> str:
    if source_type:
        candidate = source_type.strip().lower()
        if candidate == "csv":
            candidate = "file"
        if candidate in {"file", "xml", "database", "api"}:
            return candidate
    lowered = message.lower()
    if re.search(r"\bxml\b", lowered):
        return "xml"
    if re.search(r"\b(database|db|sql|oracle|db2)\b", lowered):
        return "database"
    if re.search(r"\b(api|rest|endpoint|https?://)\b", lowered):
        return "api"
    if re.search(r"\b(csv|file|data dictionary|ingest file)\b", lowered):
        return "file"
    raise ValueError("Unable to determine the ingestion type from the prompt. Specify file, xml, database, or api.")


def _extract_lob(message: str) -> str:
    match = re.search(r"\b(mim|grd|ga|rtl)\b", message, flags=re.I)
    if match:
        return match.group(1).lower()
    raise ValueError("LOB is required and must be one of mim, grd, ga, or rtl.")


def _extract_source_name(message: str, source_type: str) -> str:
    match = re.search(r"source\s+name\s+(?:is|=)\s*([\w\-./_ ]+?)(?:[.,;]|$|\n)", message, flags=re.I)
    if match:
        return match.group(1).strip()
    if source_type == "file":
        path_match = re.search(r"(?:file|path)\s*[:=]?\s*([\w\-./_]+\.csv)\b", message, flags=re.I)
        if path_match:
            return Path(path_match.group(1).strip()).stem
    if source_type == "xml":
        path_match = re.search(r"(?:file|path)\s*[:=]?\s*([\w\-./_]+\.xml)\b", message, flags=re.I)
        if path_match:
            return Path(path_match.group(1).strip()).stem
    host_match = re.search(r"host\s*[:=]?\s*([\w\-._]+)", message, flags=re.I)
    if host_match:
        return host_match.group(1).strip()
    base_url_match = re.search(r"(https?://[\w\-./]+)", message, flags=re.I)
    if base_url_match:
        return base_url_match.group(1).strip().replace("https://", "").replace("http://", "")
    raise ValueError("Source name is required. Provide a source name or a path/host value in the prompt.")


def _extract_description(message: str, source_type: str) -> str:
    if source_type == "file":
        return "File ingestion for a validated CSV data dictionary."
    if source_type == "xml":
        return "XML ingestion to convert flat repeating records into tabular form."
    if source_type == "database":
        return "Database ingestion configuration for a managed Databricks workflow."
    if source_type == "api":
        return "API ingestion configuration for a secure data source."
    return "Ingestion configuration generated from user prompt."


def _build_file_config(message: str) -> dict[str, object]:
    file_path = _extract_value(message, [
        r"ingest\s+file\s+([\w\-./_]+\.csv)",
        r"data dictionary\s*(?:path|location)?\s*[:=]?\s*([\w\-./_]+\.csv)",
        r"(?:file|path)\s*[:=]?\s*([\w\-./_]+\.csv)",
    ])
    if not file_path:
        raise ValueError("A CSV file path is required for file ingestion.")
    return {"file_path": file_path}


def _build_xml_config(message: str) -> dict[str, object]:
    xml_path = _extract_value(message, [
        r"ingest\s+xml\s+([\w\-./_]+\.xml)",
        r"xml\s*(?:file|path)\s*[:=]?\s*([\w\-./_]+\.xml)",
    ])
    if not xml_path:
        raise ValueError("An XML file path is required for XML ingestion.")
    return {"xml_path": xml_path}


def _build_database_config(message: str) -> dict[str, object]:
    platform = _extract_value(message, [r"platform\s+(?:is|=)\s*([\w\-]+)", r"(sql|db2|oracle|postgres|mysql)\b"]) 
    host = _extract_value(message, [r"host\s*(?:is|=)\s*([\w\-._]+)", r"server\s*(?:is|=)\s*([\w\-._]+)"])
    port = _extract_value(message, [r"port\s*(?:is|=)\s*(\d+)"])
    database = _extract_value(message, [r"database\s*(?:is|=)\s*([\w\-._]+)"])
    schema = _extract_value(message, [r"schema\s*(?:is|=)\s*([\w\-._]+)"])
    auth_method = _extract_value(message, [r"auth(?:entication)?\s+method\s*(?:is|=)\s*([\w\-]+)"])
    secret_ref = _extract_value(message, [r"secret\s+(?:ref|reference)\s*(?:is|=)\s*([\w\-._]+)", r"token\s*(?:ref|reference)?\s*(?:is|=)\s*([\w\-._]+)"])
    missing = [field for field, value in [
        ("platform", platform),
        ("host", host),
        ("port", port),
        ("database", database),
        ("schema", schema),
        ("auth_method", auth_method),
        ("secret_ref", secret_ref),
    ] if not value]
    if missing:
        raise ValueError(f"Database ingestion requires: {', '.join(missing)}.")
    return {
        "platform": platform,
        "host": host,
        "port": int(port),
        "database": database,
        "schema": schema,
        "auth_method": auth_method,
        "secret_ref": secret_ref,
    }


def _build_api_config(message: str) -> dict[str, object]:
    base_url = _extract_value(message, [r"(https?://[\w\-./_]+)"])
    endpoint = _extract_value(message, [r"endpoint\s*(?:is|=)\s*([\w\-./_]+)"])
    auth_method = _extract_value(message, [r"auth(?:entication)?\s+method\s*(?:is|=)\s*([\w\-]+)"])
    secret_ref = _extract_value(message, [r"secret\s+(?:ref|reference)\s*(?:is|=)\s*([\w\-._]+)", r"token\s*(?:ref|reference)?\s*(?:is|=)\s*([\w\-._]+)"])
    if not base_url:
        raise ValueError("An API base URL is required for API ingestion.")
    if not auth_method or not secret_ref:
        raise ValueError("API ingestion requires auth method and secret reference.")
    return {
        "base_url": base_url,
        "endpoint": endpoint or "/",
        "auth_method": auth_method,
        "secret_ref": secret_ref,
    }


def _extract_value(message: str, patterns: list[str]) -> str | None:
    for pattern in patterns:
        match = re.search(pattern, message, flags=re.I)
        if match:
            value = match.group(1).strip().strip('"\'')
            if value:
                return value
    return None


def _validate_ingestion_config(config: dict[str, object]) -> None:
    if config["source_type"] not in {"file", "xml", "database", "api"}:
        raise ValueError("source_type must be one of file, xml, database, or api.")
    if not config["source_name"].strip():
        raise ValueError("source_name is required.")
    if config["lob"] not in {"mim", "grd", "ga", "rtl"}:
        raise ValueError("lob must be mim, grd, ga, or rtl.")
    if config["source_type"] == "file" and not config.get("file_path"):
        raise ValueError("file_path is required for file ingestion.")
    if config["source_type"] == "xml" and not config.get("xml_path"):
        raise ValueError("xml_path is required for XML ingestion.")
    if config["source_type"] == "database":
        for required in ["platform", "host", "port", "database", "schema", "auth_method", "secret_ref"]:
            if required not in config or not config[required]:
                raise ValueError(f"{required} is required for database ingestion.")
    if config["source_type"] == "api":
        for required in ["base_url", "auth_method", "secret_ref"]:
            if required not in config or not config[required]:
                raise ValueError(f"{required} is required for API ingestion.")


def _safe_filename(value: str) -> str:
    safe = re.sub(r"[^a-z0-9_-]+", "_", value.strip().lower())
    return safe.strip("_") or "ingestion"


def _write_artifacts(config: dict[str, object]) -> IngestionGenerationResult:
    safe_name = _safe_filename(config["source_name"])
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    config_filename = f"{config['source_type']}_{safe_name}_{timestamp}.json"
    notebook_filename = f"{config['source_type']}_{safe_name}_{timestamp}.py"

    config_path = GENERATED_CONFIGS_ROOT / config_filename
    notebook_path = GENERATED_NOTEBOOKS_ROOT / notebook_filename
    config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")
    notebook_path.write_text(_render_databricks_notebook(config), encoding="utf-8")

    return IngestionGenerationResult(
        source_type=config["source_type"],
        source_name=config["source_name"],
        lob=config["lob"],
        config=config,
        config_filename=config_filename,
        notebook_filename=notebook_filename,
    )


def _render_databricks_notebook(config: dict[str, object]) -> str:
    config_json = json.dumps(config, indent=2)
    return f"""# Databricks notebook generated by Nexus
# Source type: {config['source_type']}
# Source name: {config['source_name']}
# LOB: {config['lob']}

import json

config = json.loads('''{config_json}''')


def validate_config(cfg):
    required = ['source_type', 'source_name', 'lob']
    for key in required:
        if key not in cfg or not cfg[key]:
            raise ValueError(f'Missing required config field: {key}')
    print('Configuration validated successfully.')


def run_ingestion():
    print('Starting ingestion flow for:', cfg_summary())
    validate_config(config)
    print('Ingestion configuration:')
    print(json.dumps(config, indent=2))
    print('This notebook is a generated starting point for a Databricks ingestion workflow.')


def cfg_summary() -> str:
    return f"{config['source_type'].upper()} ingestion for {config['source_name']} (LOB={config['lob']})"


if __name__ == '__main__':
    run_ingestion()
"""
