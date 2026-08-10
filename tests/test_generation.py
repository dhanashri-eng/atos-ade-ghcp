import json
from pathlib import Path
import re
from types import SimpleNamespace

import pytest

from agents.configuration_agent import ConfigurationAgent
from agents.databricks_job_agent import DatabricksJobAgent
from agents.databricks_sql_agent import DatabricksSqlAgent
from databricks_utils.connection import sql_connection_settings
from mdmf.models import IngestionRequest


def request(*csv_files: Path) -> IngestionRequest:
    return IngestionRequest(
        line_of_business="Insurance", source_name="claims", source_type="SFTP",
        source_file_path_pattern="/Volumes/main/raw/input/claims*.csv",
        output_file_path_landing="/Volumes/main/bronze/landing/claims.csv", file_type="csv", batch="daily",
        target_table_catalog="main", target_table_schema="bronze", target_table_name="claims",
        load_type="append", watermark_column="updated_at", csv_files=csv_files,
    )


def test_configuration_agent_generates_five_expected_scripts(tmp_path: Path) -> None:
    csv_file = tmp_path / "claims.csv"
    csv_file.write_text("claim_id,updated_at\n1,2026-01-01\n", encoding="utf-8")
    generated = ConfigurationAgent().run(request(csv_file), tmp_path / "sql", "autonomous_db_engineer", "bronze")
    assert {file.name for file in generated} == {
        "claims_fwkSourceRegistry.sql", "claims_fwkTriggerRegistry.sql", "claims_fwkConfigRegistry.sql",
        "claims_fwkWatermarkRegistry.sql", "claims_fwkObjectMetadata.sql",
    }
    run_directory = generated[0].parent
    assert all(file.parent == run_directory for file in generated)
    assert re.fullmatch(r"claims_[A-Z0-9]{5}", run_directory.name)
    source_sql = (run_directory / "claims_fwkSourceRegistry.sql").read_text(encoding="utf-8")
    assert source_sql.startswith("DROP TABLE IF EXISTS autonomous_db_engineer.bronze.fwk_sourceregistry_stagging;")
    assert "CREATE TABLE IF NOT EXISTS autonomous_db_engineer.bronze.fwk_sourceregistry_stagging" in source_sql
    assert "MERGE INTO autonomous_db_engineer.bronze.fwk_sourceregistry" in source_sql
    assert "input_file_path STRING" in source_sql
    assert "output_file_path_landing STRING" in source_sql
    assert "catalog_name STRING" in source_sql
    assert "schema_name STRING" in source_sql
    assert "table_name STRING" in source_sql
    assert "'/Volumes/main/raw/input/claims*.csv'" in source_sql
    assert "'/Volumes/main/bronze/landing/claims.csv'" in source_sql
    assert "'main'" in source_sql
    assert "'bronze'" in source_sql
    assert "'claims'" in source_sql
    assert "target.input_file_path = source.input_file_path" in source_sql
    assert "target.output_file_path_landing = source.output_file_path_landing" in source_sql
    assert "target.catalog_name = source.catalog_name" in source_sql
    assert "target.schema_name = source.schema_name" in source_sql
    assert "target.table_name = source.table_name" in source_sql
    statements = DatabricksSqlAgent.statements(source_sql)
    assert len(statements) == 4
    assert statements[0].startswith("DROP TABLE IF EXISTS")
    assert statements[1].startswith("CREATE TABLE")
    assert statements[2].startswith("INSERT INTO")
    assert statements[3].startswith("MERGE INTO")
    for name, (staging_table, key_column) in {
        "claims_fwkTriggerRegistry.sql": ("fwk_triggerregistry_stagging", "TriggerId"),
        "claims_fwkConfigRegistry.sql": ("fwk_configregistry_stagging", "ConfigId"),
        "claims_fwkObjectMetadata.sql": ("fwk_objectmetadata_stagging", "MetadataId"),
        "claims_fwkWatermarkRegistry.sql": ("fwk_watermarkregistry_stagging", "WatermarkId"),
    }.items():
        script = (run_directory / name).read_text(encoding="utf-8")
        statements = DatabricksSqlAgent.statements(script)
        assert len(statements) == 4
        assert statements[0] == f"DROP TABLE IF EXISTS autonomous_db_engineer.bronze.{staging_table};"
        assert "_stagging" in statements[1]
        assert f"ON target.{key_column} = source.{key_column}" in statements[3]
    trigger_sql = (run_directory / "claims_fwkTriggerRegistry.sql").read_text(encoding="utf-8")
    assert "TriggerId BIGINT, SourceId BIGINT, SourceName STRING, TriggerName STRING" in trigger_sql
    assert "FROM autonomous_db_engineer.bronze.fwk_sourceregistry_stagging AS source" in trigger_sql
    assert "source.SourceId, source.SourceName" in trigger_sql
    assert "target.SourceId = source.SourceId, target.SourceName = source.SourceName" in trigger_sql
    assert "ActiveFlag STRING, ExecutionStatus STRING" in trigger_sql
    config_sql = (run_directory / "claims_fwkConfigRegistry.sql").read_text(encoding="utf-8")
    assert "SrcHeader02 STRING, FileType STRING, ObjectName STRING, BatchGroupId BIGINT" in config_sql
    assert "'csv'" in config_sql
    assert "FROM autonomous_db_engineer.bronze.fwk_objectmetadata_stagging" in config_sql
    assert "metadata.ObjectName" in config_sql
    assert "target.SrcHeader02 = source.SrcHeader02, target.FileType = source.FileType," in config_sql
    assert "target.ObjectName = source.ObjectName" in config_sql
    object_metadata_sql = (run_directory / "claims_fwkObjectMetadata.sql").read_text(encoding="utf-8")
    assert "SourceName STRING, SourceId BIGINT, TriggerId BIGINT, TriggerName STRING" in object_metadata_sql
    assert "FROM autonomous_db_engineer.bronze.fwk_sourceregistry_stagging AS source" in object_metadata_sql
    assert "CROSS JOIN autonomous_db_engineer.bronze.fwk_triggerregistry_stagging AS trigger" in object_metadata_sql
    assert "source.SourceName, source.SourceId, trigger.TriggerId, trigger.TriggerName" in object_metadata_sql
    assert "target.SourceName = source.SourceName, target.SourceId = source.SourceId" in object_metadata_sql
    assert "target.TriggerId = source.TriggerId, target.TriggerName = source.TriggerName" in object_metadata_sql
    watermark_sql = (run_directory / "claims_fwkWatermarkRegistry.sql").read_text(encoding="utf-8")
    assert "EntityUID STRING, LastModifiedDate TIMESTAMP" in watermark_sql
    assert "NULL, NULL, NULL, NULL, NULL, 'claims', current_timestamp(), 'Admin'" in watermark_sql


def test_configuration_agent_generates_metadata_for_each_input_file(tmp_path: Path) -> None:
    claims_file = tmp_path / "claims.csv"
    claims_file.write_text("claim_id,updated_at\n1,2026-01-01\n", encoding="utf-8")
    policies_file = tmp_path / "policies.psv"
    policies_file.write_text("policy_id|status\nP1|active\n", encoding="utf-8")
    customers_file = tmp_path / "customers.tsv"
    customers_file.write_text("customer_id\tsegment\nC1\tpremium\n", encoding="utf-8")

    generated = ConfigurationAgent().run(
        request(claims_file, policies_file, customers_file), tmp_path / "sql", "autonomous_db_engineer", "bronze"
    )
    object_metadata_sql = next(file for file in generated if file.name.endswith("_fwkObjectMetadata.sql")).read_text(encoding="utf-8")

    assert object_metadata_sql.count(" AS MetadataId") == 3
    assert "'claims' AS ObjectName" in object_metadata_sql
    assert "'policies' AS ObjectName" in object_metadata_sql
    assert "'customers' AS ObjectName" in object_metadata_sql
    assert '"delimiter":"|"' in object_metadata_sql
    assert '"delimiter":"\\\\t"' in object_metadata_sql
    assert '"name":"policy_id"' in object_metadata_sql
    config_sql = next(file for file in generated if file.name.endswith("_fwkConfigRegistry.sql")).read_text(encoding="utf-8")
    assert config_sql.count(" AS ConfigId") == 3
    assert "metadata.ObjectName" in config_sql


def test_sql_connection_requires_only_the_three_databricks_settings(monkeypatch) -> None:
    monkeypatch.setenv("DATABRICKS_SERVER_HOSTNAME", "adb-test.azuredatabricks.net")
    monkeypatch.setenv("DATABRICKS_HTTP_PATH", "/sql/protocolv1/o/1/warehouse")
    monkeypatch.setenv("DATABRICKS_TOKEN", "test-token")
    assert sql_connection_settings() == {
        "DATABRICKS_SERVER_HOSTNAME": "adb-test.azuredatabricks.net",
        "DATABRICKS_HTTP_PATH": "/sql/protocolv1/o/1/warehouse",
        "DATABRICKS_TOKEN": "test-token",
    }


def test_databricks_job_agent_reads_config_and_passes_source_name(tmp_path: Path, monkeypatch) -> None:
    config_file = tmp_path / "databricks_job.json"
    config_file.write_text('{"databricks_job_id": 12345}', encoding="utf-8")
    captured: dict[str, object] = {}

    class FakeJobs:
        def run_now(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(run_id=67890)

    class FakeWorkspaceClient:
        def __init__(self, **kwargs):
            captured["connection"] = kwargs
            self.jobs = FakeJobs()

    monkeypatch.setattr("databricks.sdk.WorkspaceClient", FakeWorkspaceClient)
    monkeypatch.setattr(
        "agents.databricks_job_agent.workspace_connection_settings",
        lambda: {"host": "https://adb-test.azuredatabricks.net", "token": "test-token"},
    )

    assert DatabricksJobAgent(config_file).run("claims") == 67890
    assert captured == {
        "connection": {"host": "https://adb-test.azuredatabricks.net", "token": "test-token"},
        "job_id": 12345,
        "job_parameters": {"source_name": "claims"},
    }


def test_databricks_job_agent_requires_positive_configured_job_id(tmp_path: Path) -> None:
    config_file = tmp_path / "databricks_job.json"
    config_file.write_text('{"databricks_job_id": null}', encoding="utf-8")

    with pytest.raises(ValueError, match="databricks_job_id"):
        DatabricksJobAgent(config_file).job_id()


def test_source_registry_migration_adds_only_missing_columns() -> None:
    migration = DatabricksSqlAgent.source_registry_migration_statement(
        "autonomous_db_engineer.bronze.fwk_sourceregistry",
        {"sourceid", "input_file_path", "catalog_name", "schema_name", "table_name"},
    )
    assert migration == (
        "ALTER TABLE autonomous_db_engineer.bronze.fwk_sourceregistry ADD COLUMNS "
        "(output_file_path_landing STRING)"
    )
    assert DatabricksSqlAgent.source_registry_migration_statement(
        "autonomous_db_engineer.bronze.fwk_sourceregistry",
        {"input_file_path", "output_file_path_landing", "catalog_name", "schema_name", "table_name"},
    ) is None


def test_object_metadata_migration_adds_only_missing_columns() -> None:
    target = "autonomous_db_engineer.bronze.fwk_objectmetadata"
    assert DatabricksSqlAgent.migration_statement(
        target, {"metadataid", "sourcename"}, DatabricksSqlAgent.OBJECT_METADATA_COLUMNS
    ) == f"ALTER TABLE {target} ADD COLUMNS (SourceId BIGINT, TriggerId BIGINT, TriggerName STRING, ObjectName STRING)"
    assert DatabricksSqlAgent.migration_statement(
        target, {"sourcename", "sourceid", "triggerid", "triggername", "objectname"}, DatabricksSqlAgent.OBJECT_METADATA_COLUMNS
    ) is None


def test_trigger_registry_migration_adds_only_missing_columns() -> None:
    target = "autonomous_db_engineer.bronze.fwk_triggerregistry"
    assert DatabricksSqlAgent.migration_statement(
        target, {"triggerid"}, DatabricksSqlAgent.TRIGGER_REGISTRY_COLUMNS
    ) == f"ALTER TABLE {target} ADD COLUMNS (SourceId BIGINT, SourceName STRING)"
    assert DatabricksSqlAgent.migration_statement(
        target, {"sourceid", "sourcename"}, DatabricksSqlAgent.TRIGGER_REGISTRY_COLUMNS
    ) is None


def test_config_registry_migration_adds_only_missing_columns() -> None:
    target = "autonomous_db_engineer.bronze.fwk_configregistry"
    assert DatabricksSqlAgent.migration_statement(
        target, {"configid"}, DatabricksSqlAgent.CONFIG_REGISTRY_COLUMNS
    ) == f"ALTER TABLE {target} ADD COLUMNS (FileType STRING, ObjectName STRING)"
    assert DatabricksSqlAgent.migration_statement(
        target, {"filetype", "objectname"}, DatabricksSqlAgent.CONFIG_REGISTRY_COLUMNS
    ) is None
