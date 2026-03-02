# Lineage querying

## Endpoints
- `GET /lineage/` – list lineage events.
- `GET /lineage/audit-export/{workflow_run_id}` – export workflow audit bundle.

## Supported query modes
### 1) Global/event-prefix view
Use `event_prefix` to filter by event name prefix.

Example:
```bash
curl 'http://127.0.0.1:8000/lineage/?event_prefix=canonical_record.'
```

### 2) Workflow timeline view
Use `workflow_run_id` for all events tied to a workflow.

Example:
```bash
curl 'http://127.0.0.1:8000/lineage/?workflow_run_id=wf-123'
```

### 3) Entity timeline view
Use both `record_type` and `record_id`.

Example:
```bash
curl 'http://127.0.0.1:8000/lineage/?record_type=canonical&record_id=<uuid>'
```

Supplying only one of `record_type` or `record_id` returns HTTP 400.

## Querying guidance
- Prefer workflow-scoped queries for release validation and incident triage.
- Use entity-scoped queries to diagnose lineage gaps for a specific canonical/semantic/review record.
- Use audit export when assembling evidence for trust or compliance reviews.
