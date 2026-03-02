# Ingest → Canonicalization → Semantic Resolution → Review Execution Path

## Stage map
1. `PipelineService.run` is the entrypoint for workflow execution and delegates to `IngestService.ingest`.
2. `IngestService.ingest` stores the payload in `RawStoreService`, validates ingest envelope contract, parses payload, validates checksum, and emits ingest/canonical lineage events.
3. `CanonicalizationService.canonicalize` applies deterministic rule-engine transforms and returns a canonical record. Canonical record contract validation enforces required shape (`sample_id`, `analyte`, `value`, `unit`).
4. `SemanticResolutionService.resolve` executes deterministic dictionary mappings first. Only if deterministic mapping has no hit does ranked/inferred mapping run.
5. Ambiguous semantic mappings create a rejected assertion and a review task. `PipelineService` opens the review task via `ReviewService.open_task`.
6. Unresolved mappings produce a blocked assertion and explicit hard-fail (`UnresolvedSemanticMappingError`).

## Contract boundaries
- Ingest envelope contract: media type + schema version + parsed payload shape.
- Canonical record contract: canonical payload required fields.
- Semantic assertion contract: state-aligned fields (`semantic_code` for canonicalized, reason for rejected/blocked).
- Review task contract: semantic assertion reference, reason, and priority required.

## Failure classes handled
- `SchemaUnknownError` when the ingest schema version is unsupported.
- `ParserFailureError` when parser fails to decode input payload.
- `ChecksumMismatchError` when persisted raw payload hash differs from recorded content hash.
- `UnresolvedSemanticMappingError` when deterministic and ranked resolution both fail.

## Lineage correlation
All major transitions emit lineage events with `workflow_run_id` and a stage-specific `causation_id` in metadata so records can be correlated end-to-end.
