# Ingestion lifecycle

## Overview
The ingestion lifecycle is implemented by `PipelineService.run` delegating to `IngestService.ingest`.

## Lifecycle stages
1. **Workflow start**
   - Emit `workflow_run.started` with `workflow_run_id` and causation metadata.
2. **Access policy gate**
   - `PolicyEvaluator.evaluate_ingest_access` checks source metadata.
   - Denied requests raise `PolicyCheckFailedError`.
3. **Raw artifact storage**
   - `RawStoreService.store_raw_bytes` persists payload and content hash.
   - `raw_artifact.stored` lineage event is emitted.
4. **Parser + envelope validation**
   - Payload is parsed (`application/json` default parser).
   - Ingest envelope schema is validated (`IngestEnvelopeContract`).
   - Failures emit `ingest.parser_failed` or `ingest.schema_unknown`.
5. **Ingest record creation**
   - `CanonicalizationService.ingest_from_payload` creates ingest record.
   - `ingest.received` lineage event is emitted.
6. **Canonicalization + promotion**
   - `CanonicalizationService.canonicalize` creates canonical record.
   - Promotion policy failures emit `canonical_record.promotion_blocked`.
7. **Replay verification**
   - Replay hash comparison runs (`ReplayVerificationService.verify`).
   - `canonical_record.replay_verified` lineage event is emitted.
8. **Workflow completion**
   - `workflow_run.completed` is emitted when ingest lifecycle succeeds.

## Failure semantics
- Parser failure → `ParserFailureError`
- Unsupported schema/version envelope → `SchemaUnknownError`
- Raw payload checksum mismatch → `ChecksumMismatchError`
- Canonical promotion policy denial → `CanonicalPromotionBlockedError`

## Operational note
For full ingest + downstream semantic/review behavior, run through `PipelineService.run` rather than calling individual route stubs.
