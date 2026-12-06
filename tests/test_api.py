from fastapi.testclient import TestClient

from shrinkhala_api.app import app


client = TestClient(app)


def test_health_endpoint_reports_local_demo_mode():
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "shrinkhala-api",
        "mode": "local-demo",
    }


def test_demo_endpoint_runs_pipeline_and_returns_a_recoverable_session():
    response = client.post("/api/demo/run", json={"task": "Review the quarterly report."})

    assert response.status_code == 200
    session = response.json()
    entries = session["entries"]
    entry_types = [entry["entry_type"] for entry in entries]

    assert session["meta"]["components"]["A"].startswith("real orchestration")
    assert session["meta"]["components"]["D"].startswith("in-memory stand-in")
    assert session["meta"]["components"]["slashing corroboration"].startswith("not supplied")
    assert any(entry_type == "DETECTION" for entry_type in entry_types)
    assert any(entry_type == "HEALING_DIRECTIVE" for entry_type in entry_types)
    assert any(entry_type == "CHAIN_TRUNCATION" for entry_type in entry_types)
    assert session["verification"]["valid"] is True
    assert session["verification"]["checked"] == 5


def test_demo_session_can_be_listed_loaded_and_verified():
    created = client.post("/api/demo/run", json={"task": "Check the supplied report."}).json()
    session_id = created["session_id"]

    listed = client.get("/api/sessions")
    loaded = client.get(f"/api/sessions/{session_id}")
    verified = client.get(f"/api/sessions/{session_id}/verification")

    assert listed.status_code == 200
    assert any(row["session_id"] == session_id for row in listed.json())
    assert loaded.status_code == 200
    assert loaded.json()["session_id"] == session_id
    assert verified.status_code == 200
    assert verified.json()["valid"] is True


def test_demo_session_lookup_rejects_invalid_and_unknown_ids():
    assert client.get("/api/sessions/not-a-uuid").status_code == 422
    assert client.get("/api/sessions/00000000-0000-4000-8000-000000000001").status_code == 404


def test_demo_request_validates_task_length():
    assert client.post("/api/demo/run", json={"task": "x"}).status_code == 422
