import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import session, engine, Session

client = TestClient(app)
sample = dict(title="Checkout 503", service="payment", description="Pool timeout", severity="high")

def test_health():
    assert client.get("/health").json() == dict(status="ok", service="opspilot", version="0.2.0")

def test_openapi():
    assert "/health" in client.get("/openapi.json").json()["paths"]

def test_ready():
    assert client.get("/ready").status_code == 200

@pytest.mark.parametrize("bad", [{"title":" "}, {"severity":"urgent"}, {"status":"resolved"}])
def test_validation(bad):
    assert client.post("/incidents", json=sample | bad).status_code == 422

@pytest.fixture
def isolated():
    with engine.connect() as connection:
        txn = connection.begin()
        def override():
            with Session(connection, join_transaction_mode="create_savepoint") as db:
                yield db
        app.dependency_overrides[session] = override
        try:
            yield client
        finally:
            app.dependency_overrides.clear()
            txn.rollback()

def test_lifecycle(isolated):
    response = isolated.post("/incidents", json=sample)
    assert response.status_code == 201
    item = response.json()
    assert item["status"] == "open"
    path = f"/incidents/{item['id']}"
    assert isolated.get(path).json() == item
    assert item in isolated.get("/incidents?status=open").json()
    assert isolated.patch(path, json={"status":"invalid"}).status_code == 422
    assert isolated.patch(path, json={"status":"resolved"}).json()["status"] == "resolved"
    assert isolated.get(path).json()["status"] == "resolved"
    assert isolated.delete(path).status_code == 204
    assert isolated.get(path).status_code == 404
