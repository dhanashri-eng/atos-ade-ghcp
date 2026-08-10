from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mdmf.models import IngestionRequest


def load_prior_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"framework": {}, "sources": []}
    with path.open(encoding="utf-8") as config_file:
        return json.load(config_file)


def merge_request(prior_config: dict[str, Any], request: IngestionRequest) -> dict[str, Any]:
    """Preserve unrelated source records and replace only the selected source."""
    sources = [
        source
        for source in prior_config.get("sources", [])
        if source.get("source_name") != request.source_name
    ]
    sources.append(request.as_dict())
    return {**prior_config, "sources": sources}


def save_config(path: Path, config: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
