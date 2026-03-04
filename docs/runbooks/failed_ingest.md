# Runbook: failed ingest

## Symptoms
- Ingest call fails before canonical record creation.
- Missing `ingest.received` or `canonical_record.created` lineage events.
- Exceptions like `ParserFailureError`, `SchemaUnknownError`, `ChecksumMismatchError`, or `PolicyCheckFailedError`.
- `IdempotencyConflictError` when a key is reused with a different payload fingerprint.

## Triage steps
1. Identify `workflow_run_id` and collect lineage:
   ```bash
   curl 'http://127.0.0.1:8000/lineage/?workflow_run_id=<workflow_run_id>'
   ```
2. Check for policy denial event:
   - `policy.ingest_access.evaluated` with `allowed=false`.
3. Check parser/schema failure events:
   - `ingest.parser_failed`
   - `ingest.schema_unknown`
4. Validate input payload/media type and schema version at caller.
5. Re-run ingest in a controlled environment with same payload and metadata.
6. If duplicates are suspected, check for `ingest.duplicate_detected` events and compare idempotency key usage.

## Recovery
- Correct caller metadata (`access_denied`, schema version, media type) and replay.
- If parser issue is systemic, pin failing sample and patch parser path before retrying batch.
- If checksum mismatch appears, verify raw storage backend integrity and restart ingest from source artifact.
- If idempotency conflict occurs, mint a new key for materially different payloads; keep the same key only for true retries.
