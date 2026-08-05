# XML Ingestion Skill

Use this skill to ingest an XML document into the configured Databricks destination.

## Accepted XML contract

```xml
<records>
  <record>
    <customer_id>1001</customer_id>
    <customer_name>Alice</customer_name>
  </record>
</records>
```

- Root children must be repeating records with the same element name.
- Record children must be scalar field elements; nested fields are rejected in this MVP.
- The maximum input size is 10 MB and XML external entities are blocked.

## Deterministic transformation

1. Convert field names to `snake_case`.
2. Trim text values.
3. Remove blank records and exact duplicate records.
4. Produce cleansed CSV output and submit it to the configured local, Workspace, or Unity Catalog volume sink.
