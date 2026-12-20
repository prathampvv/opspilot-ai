from uuid import UUID, uuid4
import redis
from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from .db import engine
from .investigation import Input

router=APIRouter(tags=["Background investigations"])
queue=redis.Redis(host="127.0.0.1",port=56379,socket_connect_timeout=2,socket_timeout=8)
KEY="opspilot:jobs:v1"
FIELDS="id,incident_id,status,attempts,error,investigation_id,created_at,finished_at"

@router.post("/incidents/{incident_id}/jobs",status_code=202)
def enqueue(incident_id:int,body:Input):
    params=dict(i=incident_id,j=str(uuid4()),logs=body.logs)
    with engine.begin() as c:
        if c.scalar(text("SELECT id FROM incidents WHERE id=:i FOR KEY SHARE"),params) is None:
            raise HTTPException(404,"Incident not found")
        row=c.execute(text("INSERT INTO investigation_jobs(id,incident_id,logs) "
            "VALUES (:j,:i,:logs) ON CONFLICT DO NOTHING RETURNING "+FIELDS),params).mappings().first()
        if not row:
            active=c.scalar(text("SELECT id FROM investigation_jobs WHERE incident_id=:i "
                                 "AND status IN ('queued','running')"),params)
            raise HTTPException(409,f"Job already active: {active}. Check its status.")
        result=dict(row)
    try:
        queue.rpush(KEY,params["j"])
    except redis.RedisError:
        result["warning"]="Saved in PostgreSQL. Worker will poll for missed notifications."
    return result

@router.get("/jobs/{job_id}")
def read_job(job_id:UUID):
    with engine.connect() as c:
        row=c.execute(text("SELECT "+FIELDS+" FROM investigation_jobs WHERE id=:j"),
                      dict(j=str(job_id))).mappings().first()
        if not row:
            raise HTTPException(404,"Job not found")
        result=dict(row)
        if row["investigation_id"]:
            result["report"]=c.scalar(text("SELECT report FROM investigations WHERE id=:i"),
                                      dict(i=row["investigation_id"]))
        return result
