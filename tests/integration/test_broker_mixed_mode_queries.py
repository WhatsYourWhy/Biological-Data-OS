from __future__ import annotations

from app.services.broker_service import (
    BrokerQuery,
    BrokerService,
    DataTier,
    TenantTierPolicyHook,
)


class StubMetadataStore:
    def query(self, *, filters: dict[str, object], tenant_id: str, limit: int) -> list[dict[str, object]]:
        assert tenant_id == "tenant-a"
        assert filters["state"] == "CA"
        return [
            {
                "record_id": "rec-1",
                "payload": {"analyte": "crp", "state": "CA", "subject_id": "P-001", "tenant_id": "tenant-a"},
                "score": 0.72,
                "confidence": 0.7,
                "evidence_links": ["meta://records/rec-1"],
            }
        ]


class StubLakehouseStore:
    def query(self, *, filters: dict[str, object], tenant_id: str, limit: int) -> list[dict[str, object]]:
        assert limit == 5
        return [
            {
                "record_id": "rec-1",
                "payload": {"value": 5.3, "unit": "mg/L", "tenant_id": "tenant-a"},
                "score": 0.81,
                "confidence": 0.83,
                "evidence_links": ["lake://silver/rec-1"],
            },
            {
                "record_id": "rec-2",
                "payload": {"analyte": "crp", "value": 3.1, "subject_id": "P-002", "tenant_id": "tenant-a"},
                "score": 0.79,
                "confidence": 0.8,
                "evidence_links": ["lake://silver/rec-2"],
            },
        ]


class CrossTenantLakehouseStore(StubLakehouseStore):
    def query(self, *, filters: dict[str, object], tenant_id: str, limit: int) -> list[dict[str, object]]:
        rows = super().query(filters=filters, tenant_id=tenant_id, limit=limit)
        rows.append(
            {
                "record_id": "rec-x",
                "payload": {"analyte": "crp", "value": 9.2, "tenant_id": "tenant-b"},
                "score": 0.95,
                "confidence": 0.94,
                "evidence_links": ["lake://silver/rec-x"],
            }
        )
        return rows


class StubVectorStore:
    def search(self, *, query: str, tenant_id: str, limit: int) -> list[dict[str, object]]:
        assert "inflammation" in query
        return [
            {
                "record_id": "rec-1",
                "payload": {"semantic_match": "inflammation marker", "tenant_id": "tenant-a"},
                "score": 0.94,
                "confidence": 0.91,
                "evidence_links": ["vec://index/chunk-11"],
            }
        ]


class StubGraphStore:
    def lineage(self, *, record_ids: list[str], tenant_id: str) -> dict[str, list[str]]:
        assert tenant_id == "tenant-a"
        assert "rec-1" in record_ids
        return {
            "rec-1": ["graph://lineage/workflows/wf-12"],
            "rec-2": ["graph://lineage/workflows/wf-10"],
            "rec-x": ["graph://lineage/workflows/wf-99"],
        }


def test_broker_mixed_mode_query_returns_normalized_envelope_with_lineage_evidence() -> None:
    broker = BrokerService(
        metadata_store=StubMetadataStore(),
        lakehouse_store=StubLakehouseStore(),
        vector_store=StubVectorStore(),
        graph_store=StubGraphStore(),
        policy_hook=TenantTierPolicyHook(
            allowed_tenants={"tenant-a"},
            max_data_tier_by_tenant={"tenant-a": DataTier.INTERNAL},
        ),
    )

    response = broker.query(
        BrokerQuery(
            tenant_id="tenant-a",
            actor_id="analyst:123",
            data_tier=DataTier.INTERNAL,
            limit=5,
            structured_filters={"state": "CA"},
            semantic_query="high inflammation markers",
            lineage_for=["rec-1", "rec-2"],
        )
    )

    assert [item["record_id"] for item in response.result_set] == ["rec-1", "rec-2"]
    assert response.result_set[0]["payload"]["analyte"] == "crp"
    assert response.result_set[0]["payload"]["semantic_match"] == "inflammation marker"
    assert "graph://lineage/workflows/wf-12" in response.evidence_links["rec-1"]
    assert response.confidence_metadata["rec-1"]["rank"] == 1
    assert "subject_id" in response.policy_filtered_fields["rec-1"]
    assert "subject_id" not in response.result_set[0]["payload"]
    assert response.policy_decisions["rec-1"][0]["policy_version"] == "trust-policy.v2"


def test_broker_policy_rejects_request_when_tier_exceeds_tenant_limit() -> None:
    broker = BrokerService(
        metadata_store=StubMetadataStore(),
        lakehouse_store=StubLakehouseStore(),
        vector_store=StubVectorStore(),
        graph_store=StubGraphStore(),
        policy_hook=TenantTierPolicyHook(
            allowed_tenants={"tenant-a"},
            max_data_tier_by_tenant={"tenant-a": DataTier.PUBLIC},
        ),
    )

    response = broker.query(
        BrokerQuery(
            tenant_id="tenant-a",
            actor_id="analyst:123",
            data_tier=DataTier.INTERNAL,
            structured_filters={"state": "CA"},
            semantic_query="high inflammation markers",
        )
    )

    assert response.result_set == []
    assert response.policy_filtered_fields["request"] == ["data_tier_exceeds_limit:internal>public"]


def test_broker_denies_cross_tenant_results() -> None:
    broker = BrokerService(
        metadata_store=StubMetadataStore(),
        lakehouse_store=CrossTenantLakehouseStore(),
        vector_store=StubVectorStore(),
        graph_store=StubGraphStore(),
        policy_hook=TenantTierPolicyHook(
            allowed_tenants={"tenant-a"},
            max_data_tier_by_tenant={"tenant-a": DataTier.RESTRICTED},
        ),
    )

    response = broker.query(
        BrokerQuery(
            tenant_id="tenant-a",
            actor_id="analyst:123",
            data_tier=DataTier.INTERNAL,
            limit=5,
            structured_filters={"state": "CA"},
            semantic_query="high inflammation markers",
        )
    )

    assert "rec-x" not in [item["record_id"] for item in response.result_set]
    assert response.policy_decisions["rec-x"][0]["inputs"]["resource_tenant_id"] == "tenant-b"


def test_broker_denies_phi_for_retrieval_context() -> None:
    broker = BrokerService(
        metadata_store=StubMetadataStore(),
        lakehouse_store=StubLakehouseStore(),
        vector_store=StubVectorStore(),
        graph_store=StubGraphStore(),
        policy_hook=TenantTierPolicyHook(
            allowed_tenants={"tenant-a"},
            max_data_tier_by_tenant={"tenant-a": DataTier.RESTRICTED},
        ),
    )

    response = broker.query(
        BrokerQuery(
            tenant_id="tenant-a",
            actor_id="analyst:123",
            data_tier=DataTier.RESTRICTED,
            context_of_use="retrieval",
            structured_filters={"state": "CA"},
            semantic_query="high inflammation markers",
        )
    )

    assert response.result_set == []
    assert response.policy_filtered_fields["request"] == ["context_of_use_denied"]
