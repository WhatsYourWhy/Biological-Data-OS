# ADR 0001: Contract and Route Alignment

## Status
Accepted

## Context
The implementation had two route module locations for `review` and `lineage` (`app/api/*.py` and `app/api/routes/*.py`), while the router mixed import sources. This created naming and coverage ambiguity when validating architecture contracts and API surface consistency.

## Decision
- Consolidate executable route handlers under `app/api/routes/*` and make `app/api/router.py` source all route modules from that package.
- Keep lightweight compatibility wrappers in `app/api/review.py` and `app/api/lineage.py` to avoid breaking internal imports.
- Preserve existing semantic lifecycle including `blocked` as an explicit state for policy and unresolved mapping hard-fail scenarios.

## Rationale
- Aligns route registration with domain route module convention.
- Reduces risk of behavior drift from duplicate route handlers.
- Maintains backward compatibility while enabling gradual cleanup.

## Migration impact
- No external API path changes.
- Internal imports of `app.api.review` / `app.api.lineage` continue to work.
- Future cleanup can remove wrappers after all internal callsites import from `app.api.routes`.
