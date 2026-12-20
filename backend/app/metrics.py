"""Aggregate monitoring only. Never use user input or record IDs as labels."""
from time import perf_counter
from fastapi import Response
from prometheus_client import CollectorRegistry, Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST

def install(app, snapshot):
    registry=CollectorRegistry()
    calls=Counter("opspilot_http_requests","API requests excluding scrapes",
                  ["method","route","status"],registry=registry)
    latency=Histogram("opspilot_http_duration_seconds","Time to response headers",
                      ["route"],buckets=(.01,.05,.1,.25,.5,1,2,5,10,30,60,120,240),registry=registry)
    @app.middleware("http")
    async def record(request,call_next):
        if request.url.path=="/metrics":
            return await call_next(request)
        start=perf_counter()
        status=500
        try:
            response=await call_next(request)
            status=response.status_code
            return response
        finally:
            path=getattr(request.scope.get("route"),"path",None) or "unmatched"
            method=request.method if request.method in {"GET","POST","PUT","PATCH","DELETE","HEAD","OPTIONS"} else "OTHER"
            calls.labels(method,path,str(status)).inc()
            latency.labels(path).observe(perf_counter()-start)

    @app.get("/metrics",include_in_schema=False)
    def metrics():
        # Per-scrape gauges prevent stale values after a failed collection.
        current=CollectorRegistry()
        ok=Gauge("opspilot_snapshot_up","Operations snapshot available",registry=current)
        try:
            data=snapshot()
        except Exception:
            ok.set(0)
        else:
            ok.set(1)
            service=Gauge("opspilot_service_up","Local dependency reachable",["service"],registry=current)
            for name,up in data["services"].items():
                service.labels(name).set(int(up))
            jobs=Gauge("opspilot_jobs","Jobs by current status",["status"],registry=current)
            for state in ("queued","running","failed"):
                jobs.labels(state).set(data[state])
            Gauge("opspilot_pending_approvals","Unexpired pending approvals",registry=current).set(data["pending"])
            Gauge("opspilot_reports","Stored investigations",registry=current).set(data["reports"])
            if data["mean_seconds"] is not None:
                Gauge("opspilot_mean_investigation_seconds","Mean over saved reports",registry=current).set(data["mean_seconds"])
        return Response(generate_latest(registry)+generate_latest(current),headers={"Content-Type":CONTENT_TYPE_LATEST})
