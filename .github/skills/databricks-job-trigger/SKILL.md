---
name: databricks-job-trigger
description: 'Trigger the configured Databricks job after MDMF registry SQL execution. Use when running, configuring, validating, or troubleshooting the post-ingestion Databricks job with the source_name job parameter.'
argument-hint: 'Trigger the configured Databricks job for a source name'
user-invocable: true
disable-model-invocation: false
---

# Databricks Job Trigger

## When To Use

Use this skill to configure or run the MDMF post-ingestion Databricks job. The job must accept a `source_name` job parameter.

## Configuration

1. Set a positive integer `databricks_job_id` in [config/databricks_job.json](../../../config/databricks_job.json).
2. Ensure `.env` provides `DATABRICKS_SERVER_HOSTNAME`, `DATABRICKS_HTTP_PATH`, and `DATABRICKS_TOKEN`.
3. Confirm the Databricks token has permission to run the configured job.

## Execution Procedure

1. Run `cli.py` with the required ingestion prompt values and `--execute-sql`.
2. Let `DatabricksSqlAgent` complete all generated registry SQL scripts.
3. Run `DatabricksJobAgent` only after the SQL agent succeeds.
4. Submit the job through `WorkspaceClient.jobs.run_now` with:

```python
job_parameters={"source_name": source_name}
```

5. Report the returned Databricks `run_id`.

## Failure Handling

- Do not trigger the job when registry SQL execution fails.
- Stop with a clear error if `databricks_job_id` is missing, non-numeric, or not positive.
- Keep the job ID in the configuration file; do not place it in source code or pass it in the user prompt.
