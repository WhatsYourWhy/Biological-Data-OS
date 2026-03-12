# Documentation audit report — 2026-03-12

## Scope
Reviewed `README.md` and all markdown/json release docs under `docs/` for:
- outdated or superseded instructions,
- placeholder language,
- unresolved release sign-off metadata.

## Findings and actions

1. **Obsolete API planning doc**
   - `docs/biological_data_os_openapi_draft.md` was superseded by route/service contract docs.
   - **Action:** moved to `docs/archive/biological_data_os_openapi_draft.md` with replacement pointers.

2. **Obsolete reference-repo planning doc**
   - `docs/biological_data_os_reference_repo_plan.md` duplicated guidance now covered by authority and release-process docs.
   - **Action:** moved to `docs/archive/biological_data_os_reference_repo_plan.md` with replacement pointers.

3. **Authority index staleness**
   - `docs/biological_data_os_docs_index.md` referenced archived draft docs and pending gaps as active authorities.
   - **Action:** rewrote authority map to point to current canonical docs.

4. **Release artifact sign-off placeholder**
   - `docs/releases/v0.1.1/go-no-go-checklist.md` included `Pending` platform-owner sign-off fields.
   - **Action:** replaced with explicit `Block` decision and clear ownership gap note.

5. **Release-process freshness integration**
   - Documentation freshness checks existed but were not explicit in all release process docs.
   - **Action:** updated `docs/release_checklist.md`, `docs/doc_freshness_checklist.md`, and `docs/operations/migrations.md` to require checklist completion and release-evidence linkage.

## Validation commands used

- `rg -n "\b(TBD|Pending|pending|placeholder|draft|superseded|TODO|FIXME|vX\.Y\.Z|YYYY-MM-DD|_required_)\b" docs README.md`
- `rg -n "\b(TBD|Pending|pending|_required_)\b" docs/releases`
