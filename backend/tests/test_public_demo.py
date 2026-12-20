from unittest.mock import Mock
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app.public_demo import create_demo, Budget

URL="/api/scenarios/checkout/investigate"
HEAD={"X-OpsPilot-Demo":"1"}

def test_public_surface():
    client=TestClient(create_demo(Mock()))
    assert len(client.get("/api/scenarios").json())==3
    assert client.get("/health").json()["mode"]=="public-demo"
    for path in ("/docs","/openapi.json","/metrics","/operations","/incidents","/approvals/1","/jobs/1","/api/incidents"):
        assert client.get(path).status_code==404
    assert client.post("/approvals/1/events",headers=HEAD).status_code==404

def test_reject_input():
    call=Mock()
    c=TestClient(create_demo(call))
    assert c.post(URL).status_code==400
    assert c.post(URL,headers=HEAD,json={"logs":"private"}).status_code==400
    assert c.post(URL+"?logs=private",headers=HEAD).status_code==400
    assert c.post("/api/scenarios/other/investigate",headers=HEAD).status_code==404
    call.assert_not_called()

def test_cache_and_cooldown():
    call=Mock(return_value={"ok":True})
    c=TestClient(create_demo(call))
    assert c.post(URL,headers=HEAD).json()["cached"] is False
    assert c.post(URL,headers=HEAD).json()["cached"] is True
    assert c.post(URL.replace("checkout","storage"),headers=HEAD).status_code==429
    call.assert_called_once_with("checkout")

def test_error_redacted():
    c=TestClient(create_demo(Mock(side_effect=RuntimeError("private value"))))
    result=c.post(URL,headers=HEAD)
    assert result.status_code==503 and "private value" not in result.text
    assert c.post(URL,headers=HEAD).status_code==429

def test_budget(monkeypatch):
    now=[0]
    monkeypatch.setattr("app.public_demo.time.monotonic",lambda:now[0])
    b=Budget()
    for i in range(12):
        b.run("checkout",lambda k: {})
        now[0]+=1000
    with pytest.raises(HTTPException) as e:
        b.run("checkout",lambda k: {})
    assert e.value.status_code==429
    now[0]=86401
    assert not b.run("checkout",lambda k: {})["cached"]


def test_demo_origin(monkeypatch):
    site = "https://opspilot-example.onrender.com"
    monkeypatch.setenv("OPSPILOT_DEMO_ORIGIN",site)
    c=TestClient(create_demo(Mock(return_value={})))
    headers={"Origin":site,"Access-Control-Request-Method":"POST","Access-Control-Request-Headers":"X-OpsPilot-Demo"}
    assert c.options(URL,headers=headers).status_code==200
    assert c.options(URL,headers={**headers,"Origin":"https://other.invalid"}).status_code==400
    assert c.post(URL,headers={**HEAD,"Origin":site}).headers["access-control-allow-origin"]==site
