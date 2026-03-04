# API Route Contracts

## Uniform response metadata

Key data-bearing routes now include consistent contract metadata:

- `version_metadata`
  - `contract_version`
  - `service_version`
- `validation_outcome`
- `validation_reasons`
- evidence / lineage links (`lineage_references` or `lineage_links`)

### `POST /ingest/`

Example success response:

```json
{
  "status": "queued",
  "envelope": {
    "raw_artifact_id": "8f84...",
    "ingest_record_id": "8e51...",
    "canonical_record_id": "1fdb...",
    "canonical_id": "can-1"
  },
  "version_metadata": {
    "contract_version": "v1",
    "service_version": "1.0.0"
  },
  "validation_outcome": "pass",
  "validation_reasons": [],
  "lineage_references": [
    {
      "event_name": "canonical_record.created",
      "record_type": "canonical",
      "record_id": "1fdb..."
    }
  ]
}
```

### `GET /canonical-records/`

Each record includes `version`, validation, provenance, and lineage links:

```json
{
  "records": [
    {
      "canonical_id": "can-1",
      "record_id": "1fdb...",
      "version": {"current": 2, "latest_seen": 2},
      "version_metadata": {"contract_version": "v1", "service_version": "1.0.0"},
      "validation_outcome": "pass_with_warnings",
      "validation_reasons": ["value_outside_reference_range"],
      "quality_summary": {"missing_fields": []},
      "provenance_summary": {"resolver_version": "resolver-v2"},
      "lineage_links": {"workflow_run_id": "wf-22"}
    }
  ]
}
```

### `GET /semantic-assertions/`

Each assertion includes version + validation + lineage evidence:

```json
{
  "assertions": [
    {
      "assertion_id": "assertion-1",
      "assertion_version": 3,
      "canonical_record_id": "1fdb...",
      "state": "canonicalized",
      "version_metadata": {"contract_version": "v1", "service_version": "1.0.0"},
      "validation_outcome": "pass",
      "validation_reasons": [],
      "quality_summary": {"validation_stages": ["semantic_resolvability"]},
      "provenance_summary": {"ontology_version": "loinc-2026-01"},
      "lineage_links": {"workflow_run_id": "wf-22"}
    }
  ]
}
```

## Error contract

Policy and validation failures use a typed model:

```json
{
  "detail": {
    "code": "policy_denial",
    "message": "ingest request denied by policy",
    "reason_code": "access_denied",
    "details": {
      "route": "/ingest/"
    }
  }
}
```

Supported typed error code families:

- `policy_denial`
- `unresolved_mapping`
- `validation_rejection`
- `replay_drift`

## Event payload reason-code fields

`semantic_assertion.created` and `workflow_run.blocked` lineage events include `reason_codes` to align with escalation/audit contract checks.
