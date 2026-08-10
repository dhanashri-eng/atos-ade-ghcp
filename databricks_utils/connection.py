from __future__ import annotations

import os


REQUIRED_CONNECTION_SETTINGS = (
    "DATABRICKS_SERVER_HOSTNAME",
    "DATABRICKS_HTTP_PATH",
    "DATABRICKS_TOKEN",
)


def sql_connection_settings() -> dict[str, str]:
    settings = {name: os.environ.get(name, "").strip() for name in REQUIRED_CONNECTION_SETTINGS}
    missing = [name for name, value in settings.items() if not value]
    if missing:
        raise ValueError(f"Missing Databricks connection settings: {', '.join(missing)}")
    return settings


def workspace_connection_settings() -> dict[str, str]:
    settings = sql_connection_settings()
    return {
        "host": f"https://{settings['DATABRICKS_SERVER_HOSTNAME'].removeprefix('https://').removeprefix('http://')}",
        "token": settings["DATABRICKS_TOKEN"],
    }
