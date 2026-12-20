import json
import httpx
from fastapi.testclient import TestClient
from app.main import app
from app import investigation as ai

def test_investigation(monkeypatch):
    client = TestClient(app)
    sample = dict(title="Timeout", service="payments", severity="high", description="Pool timeout")
    item = client.post("/incidents", json=sample).json()
    path = f"/incidents/{item['id']}"
    answers = iter([dict(category="database", suggested_severity="critical", rationale="Timeout"),
                    dict(signals=["503", "invented"], hypothesis="Possible overload", next_check="Check load")])
    def fake(self, request):
        assert request.url.host == "127.0.0.1"
        return httpx.Response(200, json={"message":{"content":json.dumps(next(answers))}})
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", fake)
    try:
        result = client.post(path+"/investigate", json={"logs":"HTTP 503"})
        assert result.status_code == 200, result.text
        assert result.json()["evidence"]["signals"] == ["503"]
        assert client.get(path).json() == item
    finally:
        client.delete(path)

def test_missing():
    assert TestClient(app).post("/incidents/-1/investigate").status_code == 404

def test_logs_limit():
    assert TestClient(app).post("/incidents/1/investigate", json={"logs":"x"*3001}).status_code == 422

def test_offline(monkeypatch):
    def offline(*args):
        raise httpx.ConnectError("offline")
    monkeypatch.setattr(ai, "ask", offline)
    import pytest
    with pytest.raises(ai.HTTPException) as exc:
        ai.investigate({"id":1}, "")
    assert exc.value.status_code == 503
