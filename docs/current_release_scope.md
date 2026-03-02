# Current release scope

## Known limitations
1. **Route completeness is partial**: some route handlers are placeholders (for example ingest/workflow routes) and do not yet execute full orchestration.
2. **In-memory review task state**: `ReviewService` currently stores tasks/decisions in-memory, so review queue state is process-local unless persisted through repositories in higher-level integrations.
3. **Default parser coverage**: built-in parser behavior is JSON-first with a plain raw fallback, not a full multi-format ingestion framework.
4. **Container recipe gap**: `docker-compose.yml` references a Dockerfile that is not currently present in this repository.

## Feature flags / tunables available now
There is no centralized feature-flag service yet, but these runtime knobs function as release toggles:
- `DATABASE_URL` environment variable for storage backend selection.
- `PolicyEvaluator.minimum_confidence` for confidence gating.
- `PolicyEvaluator.regulated_fields` and `allow_regulated_output` behavior in canonical promotion.
- `PolicyEvaluator.allowed_review_decisions` for review outcome controls.
- `schema_version` passed to ingest/pipeline calls for schema enforcement.

## Non-goals for this release
- Multi-service distributed deployment (this is intentionally a monolith scaffold).
- Full production-grade workflow scheduling/queuing semantics via HTTP routes.
- Advanced ontology management and dynamic knowledge base synchronization.
- UI-based operational console; workflows are API and service driven.
- Comprehensive external parser/adaptor ecosystem beyond reference adapters.
