# Canonicalization pipeline

## Purpose
Transform validated ingest payloads into deterministic canonical records suitable for semantic resolution and replay verification.

## Pipeline behavior
1. Ingest payload is normalized into an ingest record.
2. Deterministic rules execute through the rule engine.
3. Canonical payload is assembled with required fields.
4. Promotion policy is evaluated before canonical record creation.
5. Canonical record contract is enforced.
6. Lineage records input/output references and transform metadata.

## Determinism guarantees
- Canonicalization is designed to produce stable output for identical normalized input payloads.
- Rule execution metadata is attached to canonical record metadata for replay/audit.
- Replay verification hashes the canonical payload to detect drift.

## Required canonical payload shape
At minimum:
- `sample_id`
- `analyte`
- `value`
- `unit`

## Key events
- `canonical_record.created`
- `canonical_record.replay_verified`
- `canonical_record.promotion_blocked` (failure path)
