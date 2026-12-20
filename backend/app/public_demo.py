"""Public demo only. Run as a single process. No local routers are mounted."""
import os
import time
from threading import Lock
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse

CASES = {
    "checkout": dict(id=-1, title="Checkout payments failing", service="payment-service",
        description="All customers blocked without a workaround. PostgreSQL connection pool exhausted.",
        severity="critical", logs="Database connection timeout. Active connections 100/100. Checkout HTTP 503."),
    "sessions": dict(id=-2, title="Sessions expire during login", service="session-service",
        description="Redis session cache is refusing connections. Many users are affected but some logins succeed.",
        severity="high", logs="Redis connection refused. Session cache reads failed."),
    "storage": dict(id=-3, title="Archive writes failing", service="archive-worker",
        description="Disk full. Two teams can temporarily save exports to another volume.",
        severity="medium", logs="Archive write failed: no space left on device. Disk utilization 100%.")
}

class Budget:
    """Per process, including failed attempts. A restart resets the limits."""
    def __init__(self):
        self.lock = Lock()
        self.cache = {}
        self.calls = []
        self.busy = False

    def run(self, key, invoke):
        with self.lock:
            now = time.monotonic()
            saved = self.cache.get(key)
            if saved and now - saved[0] < 900:
                return {"cached": True, "report": saved[1]}
            self.calls = [t for t in self.calls if now - t < 86400]
            if self.busy or len(self.calls) >= 12 or (self.calls and now-self.calls[-1] < 30):
                raise HTTPException(429, "Demo busy or limit reached. Try again later.")
            self.calls.append(now)
            self.busy = True
        try:
            result = invoke(key)
            with self.lock:
                self.cache[key] = (time.monotonic(), result)
            return {"cached": False, "report": result}
        finally:
            with self.lock:
                self.busy = False


def investigate(key):
    from .pipeline import graph
    case = CASES[key].copy()
    logs = case.pop("logs")
    state = graph.invoke({"incident": case, "logs": logs})
    return {"triage": state["triage"], "rag": state["rag"],
            "decision": state["decision"], "reported_severity": case["severity"]}


def create_demo(invoke):
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    budget = Budget()

    @api.middleware("http")
    async def guard(request: Request, call_next):
        if request.method == "POST":
            h = request.headers
            if (request.url.query or h.get("content-length","0") != "0"
                    or "transfer-encoding" in h or h.get("x-opspilot-demo") != "1"):
                return JSONResponse({"detail":"Only preset scenarios are accepted."}, status_code=400)
            async for chunk in request.stream():
                if chunk:
                    return JSONResponse({"detail":"Body not accepted."}, status_code=400)
        return await call_next(request)

    @api.get("/health")
    def health():
        return {"status":"ok","mode":"public-demo"}

    @api.get("/api/scenarios")
    def scenarios():
        return [{"key":k, **v} for k,v in CASES.items()]

    @api.post("/api/scenarios/{key}/investigate")
    def run(key: str, response: Response):
        if key not in CASES:
            raise HTTPException(404,"Unknown scenario")
        response.headers["Cache-Control"]="no-store"
        try:
            return budget.run(key, invoke)
        except HTTPException as exc:
            if exc.status_code == 429:
                raise HTTPException(429,"Demo or provider limit reached. Try later.") from None
            raise HTTPException(503,"Investigation temporarily unavailable.") from None
        except Exception:
            raise HTTPException(503,"Investigation temporarily unavailable.") from None

    origin = os.getenv("OPSPILOT_DEMO_ORIGIN")
    if origin:
        import re
        from fastapi.middleware.cors import CORSMiddleware
        if not re.fullmatch(r"https://[a-z0-9-]+[.]onrender[.]com", origin):
            raise RuntimeError("Expected a single HTTPS Render site origin without trailing slash")
        api.add_middleware(CORSMiddleware, allow_origins=[origin], allow_methods=["GET","POST"],
                           allow_headers=["X-OpsPilot-Demo"])

    return api


def cloud_app():
    """Uvicorn entry point: app.public_demo:cloud_app --factory"""
    from . import knowledge as kb
    from .db import engine
    if (kb.PROVIDER != "gemini" or not os.getenv("OPSPILOT_GEMINI_KEY","").strip()
            or engine.url.database!="opspilot" or not (engine.url.host or "").endswith(".neon.tech")):
        raise RuntimeError("Missing OpsPilot cloud demo configuration")
    return create_demo(investigate)
