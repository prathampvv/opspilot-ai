from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.metrics import install

def test_safe_labels():
    app=FastAPI()
    install(app,lambda:dict(pending=0,queued=1,running=0,failed=0,reports=4,mean_seconds=77,services={"Redis":True}))
    @app.get("/jobs/{job_id}")
    def job(job_id:str):
        return {"ok":True}
    client=TestClient(app)
    client.get("/jobs/private-value?note=private-note",headers={"X-Ops-Key":"private-key"})
    data=client.get("/metrics").text
    assert "private-" not in data
    assert 'route="/jobs/{job_id}"' in data
    assert 'opspilot_service_up{service="Redis"} 1.0' in data
    assert 'opspilot_mean_investigation_seconds 77.0' in data
    assert 'route="/metrics"' not in client.get("/metrics").text

def test_snapshot_failure():
    app=FastAPI()
    def unavailable():
        raise RuntimeError("private-detail")
    install(app,unavailable)
    data=TestClient(app).get("/metrics").text
    assert "opspilot_snapshot_up 0.0" in data
    assert "private-detail" not in data and "opspilot_reports" not in data
