from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Protocol

from app.policy import PolicyContext as TrustPolicyContext
from app.trust_plane import TrustPlaneGateway


class DataTier(IntEnum):
    PUBLIC = 0
    INTERNAL = 1
    RESTRICTED = 2


@dataclass(frozen=True)
class BrokerQuery:
    tenant_id: str
    actor_id: str
    data_tier: DataTier
    context_of_use: str = "retrieval"
    limit: int = 25
    structured_filters: dict[str, Any] = field(default_factory=dict)
    semantic_query: str | None = None
    lineage_for: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class BrokerResultItem:
    record_id: str
    payload: dict[str, Any]
    score: float
    confidence: float
    rank: int
    evidence_links: list[str]
    sources: list[str]


@dataclass(frozen=True)
class PolicyContext:
    tenant_id: str
    actor_id: str
    requested_data_tier: DataTier
    context_of_use: str = "retrieval"


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reason: str | None = None
    filtered_fields: list[str] = field(default_factory=list)
    provenance: dict[str, Any] | None = None


@dataclass(frozen=True)
class BrokerEnvelope:
    result_set: list[dict[str, Any]]
    evidence_links: dict[str, list[str]]
    confidence_metadata: dict[str, dict[str, float | int | list[str]]]
    policy_filtered_fields: dict[str, list[str]]
    policy_decisions: dict[str, list[dict[str, Any]]] = field(default_factory=dict)


class MetadataStore(Protocol):
    def query(self, *, filters: dict[str, Any], tenant_id: str, limit: int) -> list[dict[str, Any]]: ...


class LakehouseStore(Protocol):
    def query(self, *, filters: dict[str, Any], tenant_id: str, limit: int) -> list[dict[str, Any]]: ...


class VectorStore(Protocol):
    def search(self, *, query: str, tenant_id: str, limit: int) -> list[dict[str, Any]]: ...


class GraphStore(Protocol):
    def lineage(self, *, record_ids: list[str], tenant_id: str) -> dict[str, list[str]]: ...


class BrokerPolicyHook(Protocol):
    def evaluate_request(self, *, context: PolicyContext) -> PolicyDecision: ...

    def evaluate_result(self, *, context: PolicyContext, result: BrokerResultItem) -> PolicyDecision: ...


class TenantTierPolicyHook:
    """Default broker-level policy hook for tenant and data-tier constraints."""

    def __init__(
        self,
        *,
        allowed_tenants: set[str] | None = None,
        max_data_tier_by_tenant: dict[str, DataTier] | None = None,
        restricted_fields: set[str] | None = None,
        trust_plane: TrustPlaneGateway | None = None,
    ) -> None:
        self.allowed_tenants = allowed_tenants or set()
        self.max_data_tier_by_tenant = max_data_tier_by_tenant or {}
        self.restricted_fields = restricted_fields or {"subject_id", "national_id", "ssn"}
        self.trust_plane = trust_plane or TrustPlaneGateway()

    @staticmethod
    def _tier_name(tier: DataTier) -> str:
        return {DataTier.PUBLIC: "public", DataTier.INTERNAL: "controlled", DataTier.RESTRICTED: "phi"}[tier]

    def evaluate_request(self, *, context: PolicyContext) -> PolicyDecision:
        if self.allowed_tenants and context.tenant_id not in self.allowed_tenants:
            return PolicyDecision(allowed=False, reason=f"tenant_denied:{context.tenant_id}")

        max_tier = self.max_data_tier_by_tenant.get(context.tenant_id, DataTier.PUBLIC)
        if context.requested_data_tier > max_tier:
            return PolicyDecision(
                allowed=False,
                reason=f"data_tier_exceeds_limit:{context.requested_data_tier.name.lower()}>{max_tier.name.lower()}",
            )

        trust_context = TrustPolicyContext(
            tenant_id=context.tenant_id,
            data_policy_tier=self._tier_name(context.requested_data_tier),
            context_of_use=context.context_of_use,
            actor_id=context.actor_id,
        )
        trust_decision = self.trust_plane.evaluate_retrieval_access(
            context=trust_context,
            resource_tenant_id=context.tenant_id,
        )
        return PolicyDecision(
            allowed=trust_decision.allowed,
            reason=None if trust_decision.allowed else trust_decision.reason_code.value,
            provenance=trust_decision.to_dict().get("provenance"),
        )

    def evaluate_result(self, *, context: PolicyContext, result: BrokerResultItem) -> PolicyDecision:
        trust_context = TrustPolicyContext(
            tenant_id=context.tenant_id,
            data_policy_tier=self._tier_name(context.requested_data_tier),
            context_of_use=context.context_of_use,
            actor_id=context.actor_id,
        )
        resource_tenant_id = str(result.payload.get("tenant_id", context.tenant_id))
        trust_decision = self.trust_plane.evaluate_retrieval_access(
            context=trust_context,
            resource_tenant_id=resource_tenant_id,
        )
        if not trust_decision.allowed:
            return PolicyDecision(
                allowed=False,
                reason=trust_decision.reason_code.value,
                provenance=trust_decision.to_dict().get("provenance"),
            )

        if context.requested_data_tier < DataTier.RESTRICTED:
            filtered_fields = sorted(set(result.payload.keys()).intersection(self.restricted_fields))
            return PolicyDecision(
                allowed=True,
                filtered_fields=filtered_fields,
                provenance=trust_decision.to_dict().get("provenance"),
            )
        return PolicyDecision(allowed=True, provenance=trust_decision.to_dict().get("provenance"))


class BrokerService:
    def __init__(
        self,
        *,
        metadata_store: MetadataStore,
        lakehouse_store: LakehouseStore,
        graph_store: GraphStore,
        vector_store: VectorStore | None = None,
        policy_hook: BrokerPolicyHook | None = None,
    ) -> None:
        self.metadata_store = metadata_store
        self.lakehouse_store = lakehouse_store
        self.graph_store = graph_store
        self.vector_store = vector_store
        self.policy_hook = policy_hook or TenantTierPolicyHook()

    def query(self, request: BrokerQuery) -> BrokerEnvelope:
        context = PolicyContext(
            tenant_id=request.tenant_id,
            actor_id=request.actor_id,
            requested_data_tier=request.data_tier,
            context_of_use=request.context_of_use,
        )
        request_decision = self.policy_hook.evaluate_request(context=context)
        if not request_decision.allowed:
            return BrokerEnvelope(
                result_set=[],
                evidence_links={},
                confidence_metadata={
                    "request": {
                        "confidence": 0.0,
                        "rank": 0,
                        "score": 0.0,
                        "sources": ["policy"],
                    }
                },
                policy_filtered_fields={"request": [request_decision.reason or "policy_denied"]},
                policy_decisions={"request": [request_decision.provenance or {"reason": request_decision.reason or "policy_denied"}]},
            )

        planned_results = self._decompose_and_collect(request)
        ranked_results = sorted(
            planned_results.values(),
            key=lambda item: (item.score, item.confidence),
            reverse=True,
        )

        response: list[dict[str, Any]] = []
        evidence: dict[str, list[str]] = {}
        confidence: dict[str, dict[str, float | int | list[str]]] = {}
        policy_filtered_fields: dict[str, list[str]] = {}
        policy_decisions: dict[str, list[dict[str, Any]]] = {}

        for idx, item in enumerate(ranked_results, start=1):
            decided = self.policy_hook.evaluate_result(context=context, result=item)
            if not decided.allowed:
                policy_decisions[item.record_id] = [decided.provenance or {"reason": decided.reason or "policy_denied"}]
                continue

            payload = dict(item.payload)
            for field_name in decided.filtered_fields:
                payload.pop(field_name, None)

            response.append({"record_id": item.record_id, "payload": payload})
            evidence[item.record_id] = item.evidence_links
            confidence[item.record_id] = {
                "score": item.score,
                "confidence": item.confidence,
                "rank": idx,
                "sources": item.sources,
            }
            policy_filtered_fields[item.record_id] = decided.filtered_fields
            policy_decisions[item.record_id] = [decided.provenance or {}]

        return BrokerEnvelope(
            result_set=response,
            evidence_links=evidence,
            confidence_metadata=confidence,
            policy_filtered_fields=policy_filtered_fields,
            policy_decisions=policy_decisions,
        )

    def _decompose_and_collect(self, request: BrokerQuery) -> dict[str, BrokerResultItem]:
        merged: dict[str, BrokerResultItem] = {}

        metadata_hits = self.metadata_store.query(
            filters=request.structured_filters,
            tenant_id=request.tenant_id,
            limit=request.limit,
        )
        self._merge_hits(merged, metadata_hits, source="metadata", default_score=0.7)

        lakehouse_hits = self.lakehouse_store.query(
            filters=request.structured_filters,
            tenant_id=request.tenant_id,
            limit=request.limit,
        )
        self._merge_hits(merged, lakehouse_hits, source="lakehouse", default_score=0.8)

        if request.semantic_query and self.vector_store is not None:
            vector_hits = self.vector_store.search(
                query=request.semantic_query,
                tenant_id=request.tenant_id,
                limit=request.limit,
            )
            self._merge_hits(merged, vector_hits, source="vector", default_score=0.9)

        lineage_targets = request.lineage_for or list(merged.keys())
        lineage_map = self.graph_store.lineage(record_ids=lineage_targets, tenant_id=request.tenant_id)
        for record_id, links in lineage_map.items():
            if record_id in merged:
                merged[record_id] = BrokerResultItem(
                    record_id=merged[record_id].record_id,
                    payload=merged[record_id].payload,
                    score=merged[record_id].score,
                    confidence=merged[record_id].confidence,
                    rank=merged[record_id].rank,
                    evidence_links=[*merged[record_id].evidence_links, *links],
                    sources=merged[record_id].sources,
                )

        return merged

    def _merge_hits(
        self,
        merged: dict[str, BrokerResultItem],
        hits: list[dict[str, Any]],
        *,
        source: str,
        default_score: float,
    ) -> None:
        for hit in hits:
            record_id = str(hit["record_id"])
            score = float(hit.get("score", default_score))
            confidence = float(hit.get("confidence", score))
            payload = dict(hit.get("payload", {}))
            evidence_links = list(hit.get("evidence_links", []))
            current = merged.get(record_id)
            if current is None:
                merged[record_id] = BrokerResultItem(
                    record_id=record_id,
                    payload=payload,
                    score=score,
                    confidence=confidence,
                    rank=0,
                    evidence_links=evidence_links,
                    sources=[source],
                )
                continue

            merged[record_id] = BrokerResultItem(
                record_id=record_id,
                payload={**current.payload, **payload},
                score=max(current.score, score),
                confidence=max(current.confidence, confidence),
                rank=0,
                evidence_links=[*current.evidence_links, *evidence_links],
                sources=sorted(set([*current.sources, source])),
            )
