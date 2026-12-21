from fastapi.testclient import TestClient

from app.main import create_app


def test_health_ok():
    client = TestClient(create_app())
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_status_reports_llm_flag(monkeypatch):
    monkeypatch.setenv("LLM_DISABLED", "true")
    client = TestClient(create_app())
    body = client.get("/status").json()
    assert body == {"api": True, "llm_available": False}


def test_unknown_route_uses_error_envelope():
    client = TestClient(create_app())
    resp = client.get("/nope")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"
