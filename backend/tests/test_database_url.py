import pytest
from app.db import database_url


def test_local_database(monkeypatch):
    monkeypatch.delenv("RENDER", raising=False)
    url = database_url(None)
    assert (url.host, url.port, url.database) == ("127.0.0.1", 55432, "opspilot")


def test_render_requires_explicit_url(monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    with pytest.raises(RuntimeError):
        database_url(None)


def test_remote_database():
    url = database_url("postgresql://demo:p%40ss@db.invalid/demo?sslmode=require&channel_binding=require")
    assert url.drivername == "postgresql+psycopg"
    assert url.password == "p@ss"
    assert url.query["channel_binding"] == "require"


@pytest.mark.parametrize("value", ["", "sqlite:///demo", "postgresql://demo:p@db.invalid/demo",
                                   "postgresql://demo:p@db.invalid/demo?sslmode=disable"])
def test_reject_invalid_remote(value):
    with pytest.raises(ValueError, match="Invalid OPSPILOT_DATABASE_URL"):
        database_url(value)
