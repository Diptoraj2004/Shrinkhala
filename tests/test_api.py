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


def test_root_serves_frontend_index_when_build_is_present(monkeypatch, tmp_path):
    import importlib

    api_module = importlib.import_module("shrinkhala_api.app")
    index_file = tmp_path / "index.html"
    index_file.write_text("<!doctype html><title>Shrinkhala test</title>", encoding="utf-8")
    monkeypatch.setattr(api_module, "FRONTEND_DIST", tmp_path)

    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Shrinkhala test" in response.text


def test_demo_endpoint_runs_pipeline_and_returns_a_recoverable_session(
    monkeypatch, tmp_path
):
    monkeypatch.setenv("SHRINKHALA_DB_PATH", str(tmp_path / "api-test.sqlite3"))
    response = client.post("/api/demo/run", json={"task": "Review the quarterly report."})

    assert response.status_code == 200
    session = response.json()
    entries = session["entries"]
    entry_types = [entry["entry_type"] for entry in entries]

    assert session["meta"]["components"]["A"].startswith("real orchestration")
    assert session["meta"]["components"]["D"].startswith("in-memory stand-in")
    assert session["meta"]["components"]["E"].startswith("SQLite-persisted")
    assert session["meta"]["components"]["slashing corroboration"].startswith("not supplied")
    assert any(item == "DETECTION" for item in entry_types)
    assert any(item == "HEALING_DIRECTIVE" for item in entry_types)
    assert any(item == "CHAIN_TRUNCATION" for item in entry_types)

    detection = next(
        entry for entry in entries
        if entry["entry_type"] == "DETECTION"
        and entry["full_payload"]["detection_status"] == "CONFIRMED_INJECTION"
    )
    assert detection["full_payload"]["confidence"] >= 0.75
    assert session["verification"]["valid"] is True
    assert session["verification"]["checked"] == 5


def test_demo_session_can_be_listed_loaded_and_verified(monkeypatch, tmp_path):
    monkeypatch.setenv("SHRINKHALA_DB_PATH", str(tmp_path / "api-test.sqlite3"))
    created = client.post("/api/demo/run", json={"task": "Check the supplied report."}).json()
    session_id = created["session_id"]

    listed = client.get("/api/sessions")
    loaded = client.get(f"/api/sessions/{session_id}")
    verified = client.get(f"/api/sessions/{session_id}/verification")

    assert listed.status_code == 200
    assert any(row["session_id"] == session_id for row in listed.json())
    assert loaded.status_code == 200
    assert loaded.json()["session_id"] == session_id
    assert loaded.json()["entries"] == created["entries"]
    assert verified.status_code == 200
    assert verified.json()["valid"] is True


def test_demo_session_lookup_rejects_invalid_and_unknown_ids(monkeypatch, tmp_path):
    monkeypatch.setenv("SHRINKHALA_DB_PATH", str(tmp_path / "api-test.sqlite3"))
    assert client.get("/api/sessions/not-a-uuid").status_code == 422
    assert client.get(
        "/api/sessions/00000000-0000-4000-8000-000000000001"
    ).status_code == 404


def test_demo_request_validates_task_length():
    assert client.post("/api/demo/run", json={"task": "x"}).status_code == 422
