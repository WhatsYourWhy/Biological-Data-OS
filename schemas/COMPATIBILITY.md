# Contract Schema Versions and Compatibility Policy

All authoritative contracts are rooted in one source-of-truth layout:

- `schemas/canonical/`
- `schemas/events/`
- `schemas/api/`

Every schema includes `x-schema-version` and an `x-compatibility-policy` object with additive, breaking, and migration guidance.

## Canonical contracts

| Schema | Family | Version | Policy summary |
| --- | --- | --- | --- |
| `schemas/canonical/base_envelope_v1.json` | canonical-envelope | v1 | Additive optional metadata only; required-key changes are breaking and require migration. |
| `schemas/canonical/object_families_v1.json` | canonical-object-families | v1 | Family additions optional-only; required family-key/semantic changes are breaking and require migration. |
| `schemas/canonical/ingest_envelope_v1.json` | domain-payload-ingest-envelope | v1 | Optional ingest metadata is additive; required ingest shape changes require migration. |
| `schemas/canonical/semantic_assertion_v1.json` | domain-payload-semantic-assertion | v1 | Optional enrichment is additive; state/required-field changes are breaking and require migration. |
| `schemas/canonical/retrieval_result_v1.json` | domain-payload-retrieval-result | v1 | Optional quality details are additive; required retrieval response changes require migration. |

## Event contracts

| Schema | Family | Version | Policy summary |
| --- | --- | --- | --- |
| `schemas/events/base_envelope_v1.json` | base-event-envelope | v1 | Optional metadata growth is additive; provenance identity changes require migration. |
| `schemas/events/workflow_run_started_v1.json` | event-workflow-run-started | v1 | Optional payload growth additive; required workflow fields are breaking and require migration. |
| `schemas/events/canonical_record_created_v1.json` | event-canonical-record-created | v1 | Optional payload growth additive; required canonical linkage changes require migration. |
| `schemas/events/semantic_assertion_created_v1.json` | event-semantic-assertion-created | v1 | Optional payload enrichment additive; required semantic identifiers/state changes require migration. |

## API contracts

| Schema | Family | Version | Policy summary |
| --- | --- | --- | --- |
| `schemas/api/ingest_request_v1.json` | api-ingest-request | v1 | Optional metadata additive; required request field changes require migration. |
| `schemas/api/ingest_response_v1.json` | api-ingest-response | v1 | Optional diagnostics additive; required response field changes require migration. |
| `schemas/api/error_v1.json` | api-error | v1 | Optional details additive; required code/message/reason changes require migration. |
