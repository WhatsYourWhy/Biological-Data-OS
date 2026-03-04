from app.main import app


def test_api_route_prefixes_cover_required_domains() -> None:
    paths = set(app.openapi()["paths"].keys())

    assert "/ingest/" in paths
    assert "/canonical-records/" in paths
    assert "/semantic-assertions/" in paths
    assert "/semantic-artifacts/diff-report" in paths
    assert "/semantic-artifacts/dependency-mappings" in paths
    assert "/semantic-artifacts/recompute-plan" in paths
    assert "/semantic-artifacts/upstream-version-recompute-plan" in paths
    assert "/review/" in paths
    assert "/lineage/" in paths
    assert "/lineage/audit-export/{workflow_run_id}" in paths
    assert "/workflows/" in paths
    assert "/workflows/semantic/staleness/by-object-kind" in paths
    assert "/ready" in paths
