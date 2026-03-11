# Contracts Index

Authoritative contract schemas live under `schemas/` and are versioned by filename (`*_v1.json` or `/v1.json`). Compatibility policy is defined in `schemas/COMPATIBILITY.md`.

## Endpoint contracts

| Endpoint | Boundary service(s) | Authoritative schema files |
| --- | --- | --- |
| GET /health | api.health | schemas/payloads/domain/retrieval/result_v1.json |
| GET /ready | api.health | schemas/payloads/domain/retrieval/result_v1.json |
| GET /sources/ | source registry | schemas/payloads/domain/canonical/record_v1.json |
| POST /sources/ | source registry | schemas/payloads/domain/canonical/record_v1.json |
| GET /sources/{source_id} | source registry | schemas/payloads/domain/canonical/record_v1.json |
| PATCH /sources/{source_id} | source registry | schemas/payloads/domain/canonical/record_v1.json |
| DELETE /sources/{source_id} | source registry | schemas/payloads/domain/canonical/record_v1.json |
| POST /ingest/ | ingest, canonicalization | schemas/payloads/domain/ingest/envelope_v1.json; schemas/envelopes/canonical/v1.json |
| GET /canonical-records/ | canonicalization, retrieval | schemas/envelopes/canonical/v1.json |
| POST /semantic-artifacts/ontology-snapshots | semantic | schemas/payloads/domain/semantic/assertion_v1.json |
| POST /semantic-artifacts/alias-tables | semantic | schemas/payloads/domain/semantic/assertion_v1.json |
| POST /semantic-artifacts/crosswalk-tables | semantic | schemas/payloads/domain/semantic/assertion_v1.json |
| POST /semantic-artifacts/resolver-versions | semantic | schemas/payloads/domain/semantic/assertion_v1.json |
| POST /semantic-artifacts/conflict-policies | semantic | schemas/payloads/domain/semantic/assertion_v1.json |
| POST /semantic-artifacts/diff-report | semantic | schemas/payloads/domain/semantic/assertion_v1.json |
| POST /semantic-artifacts/dependency-mappings | semantic | schemas/payloads/domain/semantic/assertion_v1.json |
| POST /semantic-artifacts/recompute-plan | semantic | schemas/payloads/domain/semantic/assertion_v1.json |
| POST /semantic-artifacts/upstream-version-recompute-plan | semantic | schemas/payloads/domain/semantic/assertion_v1.json |
| GET /semantic-assertions/ | semantic, retrieval | schemas/payloads/domain/semantic/assertion_v1.json |
| GET /review/ | semantic | schemas/payloads/domain/semantic/assertion_v1.json |
| GET /review/observability | semantic | schemas/payloads/domain/semantic/assertion_v1.json |
| GET /lineage/ | lineage, retrieval | schemas/envelopes/events/base_v1.json |
| GET /lineage/audit-export/{workflow_run_id} | lineage | schemas/envelopes/events/base_v1.json |
| GET /workflows/ | lineage | schemas/envelopes/events/base_v1.json |
| GET /workflows/validation/outcomes/by-source-family | lineage | schemas/envelopes/events/base_v1.json |
| GET /workflows/validation/outcomes/by-connector-version | lineage | schemas/envelopes/events/base_v1.json |
| GET /workflows/semantic/staleness/by-object-kind | lineage | schemas/envelopes/events/base_v1.json |
| GET /workflows/observability | lineage | schemas/envelopes/events/base_v1.json |

## Lineage event contracts

All events use `schemas/envelopes/events/base_v1.json` as the base envelope and `schemas/payloads/domain/lineage/record_reference_v1.json` for refs.

| Event name | Authoritative schema files |
| --- | --- |
| canonical_record.created | schemas/envelopes/events/base_v1.json |
| semantic_assertion.created | schemas/envelopes/events/base_v1.json |
| semantic_assertion.rejected | schemas/envelopes/events/base_v1.json |
| semantic_assertion.approved | schemas/envelopes/events/base_v1.json |
| semantic_assertion.resolved | schemas/envelopes/events/base_v1.json |
| semantic_assertion.reprocessed | schemas/envelopes/events/base_v1.json |
| semantic_assertion.escalated | schemas/envelopes/events/base_v1.json |
| review_task.opened | schemas/envelopes/events/base_v1.json |
| review_task.resolved | schemas/envelopes/events/base_v1.json |
| workflow_run.started | schemas/envelopes/events/base_v1.json |
| workflow_run.completed | schemas/envelopes/events/base_v1.json |
| workflow_run.failed | schemas/envelopes/events/base_v1.json |
| workflow_run.blocked | schemas/envelopes/events/base_v1.json |
| workflow_run.escalation_evaluated | schemas/envelopes/events/base_v1.json |
| ingest.durability_verified | schemas/envelopes/events/base_v1.json |
| workflow_run.agent_escalated | schemas/envelopes/events/base_v1.json |
| workflow_run.retry_scheduled | schemas/envelopes/events/base_v1.json |
| workflow_run.timeout | schemas/envelopes/events/base_v1.json |
| semantic_assertion.observability_traced | schemas/envelopes/events/base_v1.json |

## Runtime model registry

| Contract family | Runtime model | Schema version | Authoritative schema file | Service boundary |
| --- | --- | --- | --- | --- |
| domain-payload-ingest-envelope | IngestEnvelopeSchemaModel | v1 | schemas/payloads/domain/ingest/envelope_v1.json | ingest, canonicalization |
| canonical-envelope | CanonicalEnvelopeSchemaModel | v1 | schemas/envelopes/canonical/v1.json | ingest, canonicalization |
| domain-payload-semantic-assertion | SemanticPayloadSchemaModel | v1 | schemas/payloads/domain/semantic/assertion_v1.json | semantic |
| base-event-envelope | BaseEventEnvelopeSchemaModel | v1 | schemas/envelopes/events/base_v1.json | lineage |
| domain-payload-retrieval-result | RetrievalResultSchemaModel | v1 | schemas/payloads/domain/retrieval/result_v1.json | retrieval |
