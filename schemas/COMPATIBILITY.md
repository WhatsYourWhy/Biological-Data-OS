# Contract Schema Versions and Compatibility Policy

All contracts follow semantic version families keyed as `vN` in file names.

## Contract families

| Family | Current version | Compatibility policy |
| --- | --- | --- |
| canonical-envelope | v1 | Additive optional fields are allowed; removing/renaming required fields is breaking (v2). |
| base-event-envelope | v1 | Additive metadata and reference fields are allowed; changing required semantics is breaking (v2). |
| domain-payload-ingest-envelope | v1 | `schema_version` and required envelope keys are stable; additive optional metadata only in v1. |
| domain-payload-canonical-record | v1 | Required canonical lab fields (`sample_id`, `analyte`, `value`, `unit`) are stable in v1. |
| domain-payload-semantic-assertion | v1 | State machine semantics are stable in v1; new required state-specific fields require v2. |
| domain-payload-lineage-record-reference | v1 | Identifier shape is stable; enum expansion is additive in v1. |
| domain-payload-retrieval-result | v1 | Quality envelope fields are append-only in v1; renames/removals require v2. |

## Rules

1. Runtime models must declare authoritative schema file path + version.
2. Service boundaries must validate payloads against runtime models linked to these schemas.
3. Docs index and runtime registry are contract-tested for drift.
