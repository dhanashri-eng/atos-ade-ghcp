from __future__ import annotations

import re
import json
from pathlib import Path
from pathlib import PurePosixPath
from typing import Iterable

from mdmf.models import IngestionRequest


def identifier(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
        raise ValueError(f"Invalid SQL identifier: {value!r}")
    return value


def literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def source_registry_sql(request: IngestionRequest, catalog: str, schema: str, source_id: int) -> str:
    staging = f"{catalog}.{schema}.fwk_sourceregistry_stagging"
    target = f"{catalog}.{schema}.fwk_sourceregistry"
    return f"""DROP TABLE IF EXISTS {staging};

CREATE TABLE IF NOT EXISTS {staging}
(
    SourceId BIGINT,
    SourceName STRING NOT NULL,
    SourceType STRING NOT NULL,
    InstanceURL STRING,
    SecretName STRING,
    IPAddress STRING,
    Port STRING,
    UserName STRING,
    SourceParameters STRING,
    input_file_path STRING,
    output_file_path_landing STRING,
    catalog_name STRING,
    schema_name STRING,
    table_name STRING,
    ActiveFlag STRING,
    LastModifiedDate TIMESTAMP,
    LastModifiedBy STRING
)
USING DELTA;

INSERT INTO {staging}
(
    SourceId, SourceName, SourceType, InstanceURL, SecretName, IPAddress,
    Port, UserName, SourceParameters, input_file_path, output_file_path_landing, catalog_name, schema_name,
    table_name, ActiveFlag, LastModifiedDate, LastModifiedBy
)
VALUES
(
    {source_id}, {literal(request.source_name)}, {literal(request.source_type)}, NULL, NULL, NULL,
    NULL, NULL, NULL, {literal(request.source_file_path_pattern)}, {literal(request.output_file_path_landing)}, {literal(request.target_table_catalog)},
    {literal(request.target_table_schema)}, {literal(request.target_table_name)}, 'Y', current_timestamp(), 'Admin'
);

MERGE INTO {target} AS target
USING {staging} AS source
ON target.SourceId = source.SourceId
WHEN MATCHED THEN UPDATE SET
    target.SourceName = source.SourceName,
    target.SourceType = source.SourceType,
    target.InstanceURL = source.InstanceURL,
    target.SecretName = source.SecretName,
    target.IPAddress = source.IPAddress,
    target.Port = source.Port,
    target.UserName = source.UserName,
    target.SourceParameters = source.SourceParameters,
    target.input_file_path = source.input_file_path,
    target.output_file_path_landing = source.output_file_path_landing,
    target.catalog_name = source.catalog_name,
    target.schema_name = source.schema_name,
    target.table_name = source.table_name,
    target.ActiveFlag = source.ActiveFlag,
    target.LastModifiedDate = source.LastModifiedDate,
    target.LastModifiedBy = source.LastModifiedBy
WHEN NOT MATCHED THEN INSERT *;
"""


FACTORY_ID = 1
TRIGGER_TYPE = "Schedule"


def trigger_registry_sql(request: IngestionRequest, catalog: str, schema: str, source_id: int, trigger_id: int) -> str:
    staging = f"{catalog}.{schema}.fwk_triggerregistry_stagging"
    target = f"{catalog}.{schema}.fwk_triggerregistry"
    source_staging = f"{catalog}.{schema}.fwk_sourceregistry_stagging"
    return f"""DROP TABLE IF EXISTS {staging};

CREATE TABLE IF NOT EXISTS {staging}
(
    TriggerId BIGINT, SourceId BIGINT, SourceName STRING, TriggerName STRING, FactoryId BIGINT, ProcessType STRING,
    StartTime TIMESTAMP, EndTime TIMESTAMP, TimeZone STRING, Frequency STRING,
    Interval INT, Hours STRING, Minutes STRING, WeekDays STRING, MonthDays STRING,
    TriggerParameters STRING, ActiveFlag STRING, ExecutionStatus STRING,
    ParentTriggerId BIGINT, TriggerType STRING, LastModifiedDate TIMESTAMP, LastModifiedBy STRING
)
USING DELTA;

INSERT INTO {staging}
(TriggerId, SourceId, SourceName, TriggerName, FactoryId, ProcessType, StartTime, EndTime, TimeZone, Frequency,
 Interval, Hours, Minutes, WeekDays, MonthDays, TriggerParameters, ActiveFlag, ExecutionStatus,
 ParentTriggerId, TriggerType, LastModifiedDate, LastModifiedBy)
SELECT
{trigger_id}, source.SourceId, source.SourceName, {literal('TR_' + request.source_name)}, {FACTORY_ID}, 'DAILY', NULL, NULL, 'UTC', 'DAILY',
1, NULL, NULL, NULL, NULL, NULL, 'Y', NULL, NULL, {literal(TRIGGER_TYPE)}, current_timestamp(), 'Admin'
FROM {source_staging} AS source
WHERE source.SourceId = {source_id};

MERGE INTO {target} AS target
USING {staging} AS source
ON target.TriggerId = source.TriggerId
WHEN MATCHED THEN UPDATE SET
    target.SourceId = source.SourceId, target.SourceName = source.SourceName,
    target.TriggerName = source.TriggerName, target.FactoryId = source.FactoryId,
    target.ProcessType = source.ProcessType, target.StartTime = source.StartTime,
    target.EndTime = source.EndTime, target.TimeZone = source.TimeZone,
    target.Frequency = source.Frequency, target.Interval = source.Interval,
    target.Hours = source.Hours, target.Minutes = source.Minutes,
    target.WeekDays = source.WeekDays, target.MonthDays = source.MonthDays,
    target.TriggerParameters = source.TriggerParameters, target.ActiveFlag = source.ActiveFlag,
    target.ExecutionStatus = source.ExecutionStatus, target.ParentTriggerId = source.ParentTriggerId,
    target.TriggerType = source.TriggerType, target.LastModifiedDate = source.LastModifiedDate,
    target.LastModifiedBy = source.LastModifiedBy
WHEN NOT MATCHED THEN INSERT *;
"""


def config_registry_sql(
    request: IngestionRequest, catalog: str, schema: str, source_id: int, trigger_id: int, config_ids: list[int]
) -> str:
    staging = f"{catalog}.{schema}.fwk_configregistry_stagging"
    target = f"{catalog}.{schema}.fwk_configregistry"
    object_metadata_staging = f"{catalog}.{schema}.fwk_objectmetadata_stagging"
    source_path = PurePosixPath(request.source_file_path_pattern)
    config_ids_sql = "\nUNION ALL\n".join(
        f"SELECT {config_id} AS ConfigId, {index + 1} AS ObjectIndex"
        for index, config_id in enumerate(config_ids)
    )
    return f"""DROP TABLE IF EXISTS {staging};

CREATE TABLE IF NOT EXISTS {staging}
(
    ConfigId BIGINT, FactoryId BIGINT, TriggerId BIGINT, SourceId BIGINT, TargetId BIGINT,
    SrcObjectType STRING, SrcDbSchema STRING, SrcFolderPath STRING, SrcObject STRING,
    SrcRelativeURL STRING, SrcHeader01 STRING, SrcHeader02 STRING, FileType STRING, ObjectName STRING, BatchGroupId BIGINT,
    ActiveFlag STRING, LastModifiedDate TIMESTAMP, LastModifiedBy STRING
)
USING DELTA;

INSERT INTO {staging}
(ConfigId, FactoryId, TriggerId, SourceId, TargetId, SrcObjectType, SrcDbSchema, SrcFolderPath,
 SrcObject, SrcRelativeURL, SrcHeader01, SrcHeader02, FileType, ObjectName, BatchGroupId, ActiveFlag, LastModifiedDate, LastModifiedBy)
SELECT
    config.ConfigId, {FACTORY_ID}, {trigger_id}, {source_id}, NULL, 'FileByPattern', NULL,
    {literal(str(source_path.parent))}, {literal(source_path.name)}, NULL, NULL, NULL, {literal(request.file_type)},
    metadata.ObjectName, NULL, 'Y', current_timestamp(), 'Admin'
FROM (
{config_ids_sql}
) AS config
INNER JOIN (
    SELECT ObjectName, ROW_NUMBER() OVER (ORDER BY MetadataId) AS ObjectIndex
    FROM {object_metadata_staging}
) AS metadata
ON config.ObjectIndex = metadata.ObjectIndex;

MERGE INTO {target} AS target
USING {staging} AS source
ON target.ConfigId = source.ConfigId
WHEN MATCHED THEN UPDATE SET
    target.FactoryId = source.FactoryId, target.TriggerId = source.TriggerId,
    target.SourceId = source.SourceId, target.TargetId = source.TargetId,
    target.SrcObjectType = source.SrcObjectType, target.SrcDbSchema = source.SrcDbSchema,
    target.SrcFolderPath = source.SrcFolderPath, target.SrcObject = source.SrcObject,
    target.SrcRelativeURL = source.SrcRelativeURL, target.SrcHeader01 = source.SrcHeader01,
    target.SrcHeader02 = source.SrcHeader02, target.FileType = source.FileType,
    target.ObjectName = source.ObjectName,
    target.BatchGroupId = source.BatchGroupId,
    target.ActiveFlag = source.ActiveFlag, target.LastModifiedDate = source.LastModifiedDate,
    target.LastModifiedBy = source.LastModifiedBy
WHEN NOT MATCHED THEN INSERT *;
"""


def watermark_registry_sql(request: IngestionRequest, catalog: str, schema: str, config_id: int, watermark_id: int) -> str:
    staging = f"{catalog}.{schema}.fwk_watermarkregistry_stagging"
    target = f"{catalog}.{schema}.fwk_watermarkregistry"
    return f"""DROP TABLE IF EXISTS {staging};

CREATE TABLE IF NOT EXISTS {staging}
(
    WatermarkId BIGINT, ConfigId BIGINT, ObjectName STRING, OldValueWmkInt BIGINT,
    NewValueWmkInt BIGINT, OldValueWmkDt TIMESTAMP, NewValueWmkDt TIMESTAMP,
    EntityUID STRING, LastModifiedDate TIMESTAMP, LastModifiedBy STRING
)
USING DELTA;

INSERT INTO {staging}
(WatermarkId, ConfigId, ObjectName, OldValueWmkInt, NewValueWmkInt, OldValueWmkDt,
 NewValueWmkDt, EntityUID, LastModifiedDate, LastModifiedBy)
VALUES
({watermark_id}, {config_id}, NULL, NULL, NULL, NULL, NULL, {literal(request.source_name)}, current_timestamp(), 'Admin');

MERGE INTO {target} AS target
USING {staging} AS source
ON target.WatermarkId = source.WatermarkId
WHEN MATCHED THEN UPDATE SET
    target.ConfigId = source.ConfigId, target.ObjectName = source.ObjectName,
    target.OldValueWmkInt = source.OldValueWmkInt, target.NewValueWmkInt = source.NewValueWmkInt,
    target.OldValueWmkDt = source.OldValueWmkDt, target.NewValueWmkDt = source.NewValueWmkDt,
    target.EntityUID = source.EntityUID, target.LastModifiedDate = source.LastModifiedDate,
    target.LastModifiedBy = source.LastModifiedBy
WHEN NOT MATCHED THEN INSERT *;
"""


def object_metadata_sql(
    request: IngestionRequest, catalog: str, schema: str, source_id: int, trigger_id: int, objects: Iterable[dict[str, object]]
) -> str:
    staging = f"{catalog}.{schema}.fwk_objectmetadata_stagging"
    target = f"{catalog}.{schema}.fwk_objectmetadata"
    source_staging = f"{catalog}.{schema}.fwk_sourceregistry_stagging"
    trigger_staging = f"{catalog}.{schema}.fwk_triggerregistry_stagging"
    object_rows = []
    for metadata in objects:
        columns = metadata["columns"]
        object_schema = json.dumps({"extractionType": "Full", "inferColumnSchema": "N", "headerFlag": "Y", "delimiter": metadata["delimiter"], "subjectArea": "Default", "readSchemaString": "Y", "dateFormat": "yyyy-MM-dd"}, separators=(",", ":"))
        column_schema = json.dumps([{"id": str(index), "name": column["name"], "type": column["data_type"]} for index, column in enumerate(columns, start=1)], separators=(",", ":"))
        object_rows.append(
            f"SELECT {metadata['metadata_id']} AS MetadataId, {literal(str(metadata['object_name']))} AS ObjectName, "
            f"{literal(object_schema)} AS ObjectSchema, {literal(column_schema)} AS ColumnSchema"
        )
    objects_sql = "\nUNION ALL\n".join(object_rows)
    return f"""DROP TABLE IF EXISTS {staging};

CREATE TABLE IF NOT EXISTS {staging}
(
    MetadataId BIGINT, SourceName STRING, SourceId BIGINT, TriggerId BIGINT, TriggerName STRING, ObjectName STRING, ModuleName STRING, ObjectSchema STRING,
    ColumnSchema STRING, EffectiveStartDate TIMESTAMP, EffectiveEndDate TIMESTAMP,
    CurrentFlag STRING, LastModifiedDate TIMESTAMP, LastModifiedBy STRING
)
USING DELTA;

INSERT INTO {staging}
(MetadataId, SourceName, SourceId, TriggerId, TriggerName, ObjectName, ModuleName, ObjectSchema, ColumnSchema, EffectiveStartDate,
 EffectiveEndDate, CurrentFlag, LastModifiedDate, LastModifiedBy)
SELECT
    objects.MetadataId, source.SourceName, source.SourceId, trigger.TriggerId, trigger.TriggerName,
    objects.ObjectName, 'Data Ingestion', objects.ObjectSchema, objects.ColumnSchema,
        current_timestamp(), NULL, 'Y', current_timestamp(), 'Admin'
FROM {source_staging} AS source
CROSS JOIN {trigger_staging} AS trigger
CROSS JOIN (
{objects_sql}
) AS objects
WHERE source.SourceId = {source_id}
    AND trigger.TriggerId = {trigger_id};

MERGE INTO {target} AS target
USING {staging} AS source
ON target.MetadataId = source.MetadataId
WHEN MATCHED THEN UPDATE SET
    target.SourceName = source.SourceName, target.SourceId = source.SourceId,
    target.TriggerId = source.TriggerId, target.TriggerName = source.TriggerName,
    target.ObjectName = source.ObjectName, target.ModuleName = source.ModuleName,
    target.ObjectSchema = source.ObjectSchema, target.ColumnSchema = source.ColumnSchema,
    target.EffectiveStartDate = source.EffectiveStartDate, target.EffectiveEndDate = source.EffectiveEndDate,
    target.CurrentFlag = source.CurrentFlag, target.LastModifiedDate = source.LastModifiedDate,
    target.LastModifiedBy = source.LastModifiedBy
WHEN NOT MATCHED THEN INSERT *;
"""


def write_sql_files(output_directory: Path, request: IngestionRequest, catalog: str, schema: str, source_id: int, trigger_id: int, config_ids: list[int], watermark_id: int, objects: list[dict[str, object]]) -> list[Path]:
    output_directory.mkdir(parents=True, exist_ok=True)
    source = identifier(request.source_name)
    contents = {
        f"{source}_fwkSourceRegistry.sql": source_registry_sql(request, catalog, schema, source_id),
        f"{source}_fwkTriggerRegistry.sql": trigger_registry_sql(request, catalog, schema, source_id, trigger_id),
        f"{source}_fwkObjectMetadata.sql": object_metadata_sql(request, catalog, schema, source_id, trigger_id, objects),
        f"{source}_fwkConfigRegistry.sql": config_registry_sql(request, catalog, schema, source_id, trigger_id, config_ids),
        f"{source}_fwkWatermarkRegistry.sql": watermark_registry_sql(request, catalog, schema, config_ids[0], watermark_id),
    }
    paths = []
    for name, content in contents.items():
        path = output_directory / name
        path.write_text(content, encoding="utf-8")
        paths.append(path)
    return paths
