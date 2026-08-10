from __future__ import annotations

from pathlib import Path
import re

from databricks_utils.connection import sql_connection_settings


class DatabricksSqlAgent:
    """Runs generated SQL through the configured Databricks SQL HTTP endpoint."""

    SOURCE_REGISTRY_COLUMNS = {
        "input_file_path": "STRING",
        "output_file_path_landing": "STRING",
        "catalog_name": "STRING",
        "schema_name": "STRING",
        "table_name": "STRING",
    }
    OBJECT_METADATA_COLUMNS = {
        "SourceName": "STRING",
        "SourceId": "BIGINT",
        "TriggerId": "BIGINT",
        "TriggerName": "STRING",
        "ObjectName": "STRING",
    }
    TRIGGER_REGISTRY_COLUMNS = {
        "SourceId": "BIGINT",
        "SourceName": "STRING",
    }
    CONFIG_REGISTRY_COLUMNS = {
        "FileType": "STRING",
        "ObjectName": "STRING",
    }

    @staticmethod
    def statements(script: str) -> list[str]:
        """Split a SQL script on statement terminators outside quoted literals."""
        statements = []
        current = []
        in_string = False
        index = 0
        while index < len(script):
            character = script[index]
            current.append(character)
            if character == "'":
                if in_string and index + 1 < len(script) and script[index + 1] == "'":
                    current.append(script[index + 1])
                    index += 1
                else:
                    in_string = not in_string
            elif character == ";" and not in_string:
                statement = "".join(current).strip()
                if statement:
                    statements.append(statement)
                current = []
            index += 1

        remaining = "".join(current).strip()
        if remaining:
            statements.append(remaining)
        return statements

    @classmethod
    def source_registry_migration_statement(cls, target: str, existing_columns: set[str]) -> str | None:
        missing = [
            f"{column} {data_type}"
            for column, data_type in cls.SOURCE_REGISTRY_COLUMNS.items()
            if column.lower() not in existing_columns
        ]
        if not missing:
            return None
        return f"ALTER TABLE {target} ADD COLUMNS ({', '.join(missing)})"

    @staticmethod
    def source_registry_target(script: str) -> str:
        match = re.search(r"MERGE INTO\s+([A-Za-z0-9_.]+)\s+AS target", script)
        if not match:
            raise ValueError("Could not determine the target table from the generated SQL.")
        return match.group(1)

    @classmethod
    def migration_statement(cls, target: str, existing_columns: set[str], required_columns: dict[str, str]) -> str | None:
        missing = [
            f"{column} {data_type}"
            for column, data_type in required_columns.items()
            if column.lower() not in existing_columns
        ]
        if not missing:
            return None
        return f"ALTER TABLE {target} ADD COLUMNS ({', '.join(missing)})"

    def ensure_source_registry_columns(self, cursor, source_registry_file: Path) -> None:
        script = source_registry_file.read_text(encoding="utf-8")
        target = self.source_registry_target(script)
        cursor.execute(f"DESCRIBE TABLE {target}")
        existing_columns = {row[0].lower() for row in cursor.fetchall()}
        migration = self.migration_statement(target, existing_columns, self.SOURCE_REGISTRY_COLUMNS)
        if migration:
            cursor.execute(migration)

    def ensure_object_metadata_columns(self, cursor, object_metadata_file: Path) -> None:
        script = object_metadata_file.read_text(encoding="utf-8")
        target = self.source_registry_target(script)
        cursor.execute(f"DESCRIBE TABLE {target}")
        existing_columns = {row[0].lower() for row in cursor.fetchall()}
        migration = self.migration_statement(target, existing_columns, self.OBJECT_METADATA_COLUMNS)
        if migration:
            cursor.execute(migration)

    def ensure_trigger_registry_columns(self, cursor, trigger_registry_file: Path) -> None:
        script = trigger_registry_file.read_text(encoding="utf-8")
        target = self.source_registry_target(script)
        cursor.execute(f"DESCRIBE TABLE {target}")
        existing_columns = {row[0].lower() for row in cursor.fetchall()}
        migration = self.migration_statement(target, existing_columns, self.TRIGGER_REGISTRY_COLUMNS)
        if migration:
            cursor.execute(migration)

    def ensure_config_registry_columns(self, cursor, config_registry_file: Path) -> None:
        script = config_registry_file.read_text(encoding="utf-8")
        target = self.source_registry_target(script)
        cursor.execute(f"DESCRIBE TABLE {target}")
        existing_columns = {row[0].lower() for row in cursor.fetchall()}
        migration = self.migration_statement(target, existing_columns, self.CONFIG_REGISTRY_COLUMNS)
        if migration:
            cursor.execute(migration)

    def run(self, sql_files: list[Path]) -> None:
        from databricks import sql

        settings = sql_connection_settings()
        with sql.connect(
            server_hostname=settings["DATABRICKS_SERVER_HOSTNAME"],
            http_path=settings["DATABRICKS_HTTP_PATH"],
            access_token=settings["DATABRICKS_TOKEN"],
        ) as connection:
            with connection.cursor() as cursor:
                for sql_file in sql_files:
                    if sql_file.name.endswith("_fwkSourceRegistry.sql"):
                        self.ensure_source_registry_columns(cursor, sql_file)
                    if sql_file.name.endswith("_fwkTriggerRegistry.sql"):
                        self.ensure_trigger_registry_columns(cursor, sql_file)
                    if sql_file.name.endswith("_fwkConfigRegistry.sql"):
                        self.ensure_config_registry_columns(cursor, sql_file)
                    if sql_file.name.endswith("_fwkObjectMetadata.sql"):
                        self.ensure_object_metadata_columns(cursor, sql_file)
                    for statement in self.statements(sql_file.read_text(encoding="utf-8")):
                        cursor.execute(statement)
