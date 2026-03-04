# Runbook: parser failure spike

## Symptoms
- `parser_failure_rate` exceeds SLO threshold.
- Lineage events show repeated `ingest.parser_failed` for multiple sources.

## Triage steps
1. Pull workflow samples with parser failures and group by `media_type` + source connector version.
2. Check whether failures are concentrated on one schema version.
3. Validate payload examples against `IngestEnvelopeContract` assumptions.
4. Confirm whether transport validation is failing before parser invocation.

## Recovery
- Roll back connector/parser change if failures are release-correlated.
- Apply parser hotfix and replay failed payloads from raw artifact IDs.
- If upstream payload contract changed, pin source to previous contract and coordinate schema migration.
