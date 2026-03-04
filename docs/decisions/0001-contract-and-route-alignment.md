# ADR 0001: Contract and Route Alignment

## Status
Accepted

## Context
The implementation had two route module locations for `review` and `lineage` (`app/api/*.py` and `app/api/routes/*.py`), while the router mixed import sources. This created naming and coverage ambiguity when validating architecture contracts and API surface consistency.

## Decision
- Consolidate executable route handlers under `app/api/routes/*` and make `app/api/router.py` source all route modules from that package.
- Remove legacy compatibility wrappers in `app/api/review.py` and `app/api/lineage.py` now that no internal callsites depend on them.
- Preserve existing semantic lifecycle including `blocked` as an explicit state for policy and unresolved mapping hard-fail scenarios.

## Rationale
- Aligns route registration with domain route module convention.
- Reduces risk of behavior drift from duplicate route handlers.
- Completes route consolidation and removes dead import paths that can hide drift.

## Migration impact
- No external API path changes.
- Internal imports must use `app.api.routes.review` / `app.api.routes.lineage`.
- Wrapper modules were removed as part of this release hardening.
