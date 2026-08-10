# Configuration Generation

## Inputs
Use the request fields and input CSV. A header-only CSV means every source column is `STRING`; a CSV with `column_name,data_type` columns is treated as an explicit schema.

## Output
Create exactly five `.sql` files named with `<source_name>_fwk...`. The source registry script must create the staging table, insert a source record, and merge it into the framework registry on `SourceId`.
