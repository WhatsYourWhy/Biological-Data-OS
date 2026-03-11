# API Route Contracts

## Active HTTP route groups

The router currently mounts:

- `GET /health`
- `GET /ready`
- `POST /ingest/`
- `GET|POST|PATCH|DELETE /sources...`
- `GET /canonical-records/`
- `GET /semantic-assertions/`
- `POST /semantic-artifacts/...`
- `GET /review/`
- `GET /review/observability`
- `GET /lineage/`
- `GET /lineage/audit-export/{workflow_run_id}`
- `GET /workflows/`
- `GET /workflows/observability`
- `GET /workflows/validation/outcomes/by-source-family`
- `GET /workflows/validation/outcomes/by-connector-version`
- `GET /workflows/semantic/staleness/by-object-kind`

## Uniform response metadata

Data-bearing routes expose consistent metadata fields where applicable:

- `version_metadata`
  - `contract_version`
  - `service_version`
- `validation_outcome`
- `validation_reasons`
- lineage evidence (`lineage_references` or `lineage_links`)

### `POST /ingest/` success shape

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

### `GET /canonical-records/` and `GET /semantic-assertions/`

Both responses return typed lists (`records` / `assertions`) with version, validation, provenance, and lineage link metadata.

## Error contract

Policy and validation failures use a typed model under `detail`:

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

Supported error code families:

- `policy_denial`
- `unresolved_mapping`
- `validation_rejection`
- `replay_drift`

## Notes on partial endpoints

- `GET /workflows/` is intentionally minimal and currently returns an empty list placeholder.
- Retrieval operations (`lookup_record`, `filter_cohort`, `semantic_search`, `traverse_lineage`) are currently service-level APIs and are not mounted as HTTP routes.
