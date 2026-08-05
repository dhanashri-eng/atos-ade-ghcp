# Standard File Ingestion Skill

The accepted MVP input is a UTF-8 CSV data dictionary below 10 MB, stored beneath `uploads/` or `samples/`.

The first row must contain exactly these required headers (additional headers are allowed):

`column_name,data_type,nullable,description`

For every subsequent row:

1. `column_name` is required and is preserved exactly.
2. `data_type` is required.
3. `nullable` and `description` may be empty.
4. After parsing, return a no-side-effect plan with the source path, parsed columns, `awaiting_generation` stage, and `side_effects: false`.

Do not read files outside the approved upload roots. Do not execute database, pipeline, GitHub, or deployment operations.
