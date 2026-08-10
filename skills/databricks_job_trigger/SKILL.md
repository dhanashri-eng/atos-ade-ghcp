# Databricks Job Trigger

## Inputs
Read `databricks_job_id` from `config/databricks_job.json`. The configured Databricks job must accept a `source_name` job parameter.

## Execution
Run only after the Databricks SQL execution agent completes successfully. Trigger the configured Databricks job with:

```python
job_parameters={"source_name": source_name}
```

## Output
Return the Databricks job `run_id`. Fail clearly when `databricks_job_id` is missing, non-numeric, or not positive.
