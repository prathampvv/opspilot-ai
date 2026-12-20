"""Local dependency checks and aggregate counts. No keys, prompts or logs returned."""
import httpx
import redis
from fastapi import APIRouter
from sqlalchemy import text
from .db import engine

router=APIRouter(tags=["Operations"])

@router.get("/operations")
def operations():
    with engine.connect() as c:
        result=dict(c.execute(text("""
          SELECT
          (SELECT count(*) FROM approvals WHERE status='pending' AND expires_at>now()) AS pending,
          (SELECT count(*) FROM investigation_jobs WHERE status='queued') AS queued,
          (SELECT count(*) FROM investigation_jobs WHERE status='running') AS running,
          (SELECT count(*) FROM investigation_jobs WHERE status='failed') AS failed,
          (SELECT count(*) FROM investigations) AS reports,
          (SELECT round(avg(CAST(report->>'elapsed_ms' AS numeric))/1000,1)
           FROM investigations) AS mean_seconds
        """)).mappings().one())
    services={"PostgreSQL":True}
    try:
        with redis.Redis(host="127.0.0.1",port=56379,socket_timeout=1,socket_connect_timeout=1) as r:
            services["Redis"]=bool(r.ping())
    except redis.RedisError:
        services["Redis"]=False
    with httpx.Client(timeout=1.5,trust_env=False) as client:
        for name,url in [("Ollama","http://127.0.0.1:11434/api/tags"),("n8n","http://127.0.0.1:5678/healthz")]:
            try:
                services[name]=client.get(url).is_success
            except httpx.HTTPError:
                services[name]=False
    return dict(**result,services=services)
