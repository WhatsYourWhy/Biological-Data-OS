from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_ingest_to_canonical_flow_placeholder() -> None:
    ingest_response = client.post("/ingest/")
    canonical_response = client.get("/canonical-records/")

    assert ingest_response.status_code == 200
    assert canonical_response.status_code == 200
    assert canonical_response.json() == {"records": []}
