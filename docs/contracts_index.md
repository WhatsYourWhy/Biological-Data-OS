# Contracts Index

Authoritative contract schemas live under `schemas/canonical/`, `schemas/events/`, and `schemas/api/` and are versioned with `_vN.json` filenames.

## Endpoint contracts

| Endpoint | Boundary service(s) | Authoritative schema files |
| --- | --- | --- |
| GET /health | api.health | schemas/canonical/retrieval_result_v1.json |
| GET /ready | api.health | schemas/canonical/retrieval_result_v1.json |
| GET /sources/ | source registry | schemas/api/error_v1.json |
| POST /sources/ | source registry | schemas/api/error_v1.json |
| GET /sources/{source_id} | source registry | schemas/api/error_v1.json |
| PATCH /sources/{source_id} | source registry | schemas/api/error_v1.json |
| DELETE /sources/{source_id} | source registry | schemas/api/error_v1.json |
| POST /ingest/ | ingest, canonicalization | schemas/api/ingest_request_v1.json; schemas/api/ingest_response_v1.json; schemas/canonical/ingest_envelope_v1.json |
| GET /canonical-records/ | canonicalization, retrieval | schemas/canonical/base_envelope_v1.json; schemas/canonical/object_families_v1.json |
| POST /semantic-artifacts/ontology-snapshots | semantic | schemas/canonical/semantic_assertion_v1.json |
| POST /semantic-artifacts/alias-tables | semantic | schemas/canonical/semantic_assertion_v1.json |
| POST /semantic-artifacts/crosswalk-tables | semantic | schemas/canonical/semantic_assertion_v1.json |
| POST /semantic-artifacts/resolver-versions | semantic | schemas/canonical/semantic_assertion_v1.json |
| POST /semantic-artifacts/conflict-policies | semantic | schemas/canonical/semantic_assertion_v1.json |
| POST /semantic-artifacts/diff-report | semantic | schemas/canonical/semantic_assertion_v1.json |
| POST /semantic-artifacts/dependency-mappings | semantic | schemas/canonical/semantic_assertion_v1.json |
| POST /semantic-artifacts/recompute-plan | semantic | schemas/canonical/semantic_assertion_v1.json |
| POST /semantic-artifacts/upstream-version-recompute-plan | semantic | schemas/canonical/semantic_assertion_v1.json |
| GET /semantic-assertions/ | semantic, retrieval | schemas/canonical/semantic_assertion_v1.json |
| GET /review/ | semantic | schemas/canonical/semantic_assertion_v1.json |
| GET /review/observability | semantic | schemas/canonical/semantic_assertion_v1.json |
| GET /lineage/ | lineage, retrieval | schemas/events/base_envelope_v1.json |
| GET /lineage/audit-export/{workflow_run_id} | lineage | schemas/events/base_envelope_v1.json |
| GET /workflows/ | lineage | schemas/events/base_envelope_v1.json |
| GET /workflows/validation/outcomes/by-source-family | lineage | schemas/events/base_envelope_v1.json |
| GET /workflows/validation/outcomes/by-connector-version | lineage | schemas/events/base_envelope_v1.json |
| GET /workflows/semantic/staleness/by-object-kind | lineage | schemas/events/base_envelope_v1.json |
| GET /workflows/observability | lineage | schemas/events/base_envelope_v1.json |

## Lineage event contracts

| Event name | Authoritative schema file |
| --- | --- |
| semantic_assertion.observability_traced | schemas/events/base_envelope_v1.json |
| semantic_assertion.rejected | schemas/events/base_envelope_v1.json |
| workflow_run.retry_scheduled | schemas/events/base_envelope_v1.json |
| ingest.durability_verified | schemas/events/base_envelope_v1.json |
| semantic_assertion.escalated | schemas/events/base_envelope_v1.json |
| review_task.resolved | schemas/events/base_envelope_v1.json |
| review_task.duplicate_detected | schemas/events/base_envelope_v1.json |
| workflow_run.started | schemas/events/workflow_run_started_v1.json |
| workflow_run.agent_escalated | schemas/events/base_envelope_v1.json |
| semantic_assertion.created | schemas/events/semantic_assertion_created_v1.json |
| workflow_run.failed | schemas/events/base_envelope_v1.json |
| semantic_assertion.approved | schemas/events/base_envelope_v1.json |
| canonical_record.created | schemas/events/canonical_record_created_v1.json |
| workflow_run.blocked | schemas/events/base_envelope_v1.json |
| workflow_run.timeout | schemas/events/base_envelope_v1.json |
| workflow_run.completed | schemas/events/base_envelope_v1.json |
| semantic_assertion.reprocessed | schemas/events/base_envelope_v1.json |
| workflow_run.escalation_evaluated | schemas/events/base_envelope_v1.json |
| review_task.opened | schemas/events/base_envelope_v1.json |
| semantic_assertion.resolved | schemas/events/base_envelope_v1.json |

## Runtime model registry

| Contract family | Runtime model | Schema version | Authoritative schema file | Service boundary |
| --- | --- | --- | --- | --- |
| domain-payload-ingest-envelope | IngestEnvelopeSchemaModel | v1 | schemas/canonical/ingest_envelope_v1.json | ingest, canonicalization |
| canonical-envelope | CanonicalEnvelopeSchemaModel | v1 | schemas/canonical/base_envelope_v1.json | ingest, canonicalization |
| domain-payload-semantic-assertion | SemanticPayloadSchemaModel | v1 | schemas/canonical/semantic_assertion_v1.json | semantic |
| base-event-envelope | BaseEventEnvelopeSchemaModel | v1 | schemas/events/base_envelope_v1.json | lineage |
| domain-payload-retrieval-result | RetrievalResultSchemaModel | v1 | schemas/canonical/retrieval_result_v1.json | retrieval |
