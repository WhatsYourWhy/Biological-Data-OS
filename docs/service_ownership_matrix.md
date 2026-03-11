# Service Ownership Matrix

This matrix defines operational ownership and runtime assumptions for trust-plane-adjacent services. It also marks extraction targets without changing current in-process behavior.

| Service Contract | Primary Owner | Runtime Implementation (today) | Failure Semantics | Scaling Assumptions | Future Split Candidate |
|---|---|---|---|---|---|
| Artifact Registry | Data Platform | `RawStoreService` | Write/read failures are fail-closed for ingest path (`checksum`/storage errors block promotion). | Hash-based keying is O(1) lookup; memory backend for local/dev, filesystem backend for single-node durability. | Candidate: managed object-store adapter and independent artifact service.
| Canonicalization | Data Semantics | `CanonicalizationService` | Fail-closed on policy denial and canonical validation failures; no partial canonical promotion. | CPU-bound rules; linear in payload size; safe to scale horizontally with stateless workers. | Candidate: isolated canonicalization worker pool.
| Semantic Resolution | Data Semantics | `SemanticResolutionService` | Fail-closed on trust-policy denial; unresolved and ambiguous states route to review/escalation. | Deterministic lookup first, optional ranked mapper fallback; cache bounded (`lru_cache`) for analyte reuse. | Candidate: dedicated resolver service with model/version pinning.
| Lineage | Trust & Governance | `LineageService` | Fail-closed on required critical event gaps (`LineageCompletenessError`); protects audit chain quality. | In-memory for unit/runtime fallback, DB-backed repository for durable workflows; append-heavy write profile. | Candidate: append-only lineage event service.
| Workflow Orchestrator | Workflow Platform | `PipelineService` | Fail-closed on policy gate failures; retry/timeout semantics confined to semantic phase. | Stateless orchestration with idempotency cache; horizontal scale by workflow key partitioning. | Candidate: external orchestrator/runtime controller.
| Retrieval Broker | Data Access Platform | `BrokerService` (+ `TenantTierPolicyHook`) | Fail-closed for denied request/result policy decisions; data-tier filtering strips restricted fields. | Fan-out to metadata/lakehouse/graph stores; optional vector backend for incremental recall improvements. | Candidate: independent retrieval API/gateway service.
| Audit Event Service | Trust & Governance | `TrustPlaneGateway.append_event` routed to `LineageService` | Fail-closed when lineage contract enforcement fails; no silent trust-plane bypass. | Event append is lightweight; persistence layer determines sustained throughput ceiling. | Candidate: dedicated immutable audit ledger writer.

## Notes

- Runtime dependency wiring now resolves implementations through interface contracts in `app/services/interfaces.py` and `app/services/runtime.py`.
- Split candidates are documentation markers only; no current behavior or deployment topology changed in this update.
