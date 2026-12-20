"""Local demo only. The database row is the durable workflow checkpoint."""
import os
import secrets
from typing import Literal
from fastapi import APIRouter, Security, HTTPException
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from .db import engine
from .policy import ACTION,eligible,transition

router=APIRouter(tags=["Approvals"])
header=APIKeyHeader(name="X-Ops-Key",auto_error=False)

def role(key):
    operator=os.getenv("OPS_OPERATOR_KEY","")
    reviewer=os.getenv("OPS_REVIEWER_KEY","")
    if min(len(operator),len(reviewer))<32 or operator==reviewer:
        raise HTTPException(503,"Configure distinct local approval keys before starting the server.")
    for name,value in [("operator",operator),("reviewer",reviewer)]:
        if key and secrets.compare_digest(value.encode(),key.encode()):
            return name
    raise HTTPException(401,"Invalid approval key")

def log(c,i,actor,event,note):
    c.execute(text("""INSERT INTO approval_events(approval_id,actor,event,note)
                    VALUES (:i,:actor,:event,:note)"""),dict(i=i,actor=actor,event=event,note=note))

def checkpoint(c,i):
    row=c.execute(text("""SELECT *,clock_timestamp()>=expires_at AS expired FROM approvals
                          WHERE id=:i FOR UPDATE"""),dict(i=i)).mappings().first()
    if not row:
        raise HTTPException(404,"Unknown approval")
    return dict(row)

def verify(c,i):
    row=c.execute(text("""SELECT v.report,v.incident_id,s.service,s.status FROM investigations v
        JOIN incidents s ON v.incident_id=s.id WHERE v.id=:i FOR UPDATE OF s"""),dict(i=i)).mappings().first()
    if not row:
        raise HTTPException(404,"Unknown investigation")
    latest=c.scalar(text("SELECT max(id) FROM investigations WHERE incident_id=:i"),dict(i=row["incident_id"]))
    if latest!=i or row["status"]=="resolved" or not eligible(row["report"]):
        raise HTTPException(409,"Requires latest eligible investigation of an unresolved incident.")
    return row["service"]

@router.post("/investigations/{investigation_id}/approval",status_code=201)
def propose(investigation_id:int,key:str=Security(header)):
    if role(key)!="operator":
        raise HTTPException(403,"Operator required")
    with engine.begin() as c:
        target=verify(c,investigation_id)
        i=c.scalar(text("""INSERT INTO approvals(investigation_id,action,target) VALUES (:v,:a,:t)
            ON CONFLICT (investigation_id) DO NOTHING RETURNING id"""),
            dict(v=investigation_id,a=ACTION,t=target))
        if i is None:
            prior=c.scalar(text("SELECT id FROM approvals WHERE investigation_id=:v"),dict(v=investigation_id))
            raise HTTPException(409,f"Proposal already exists: {prior}")
        log(c,i,"operator","pending","Simulation only. No changes to live services.")
        return checkpoint(c,i)

@router.get("/approvals/{approval_id}")
def history(approval_id:int,key:str=Security(header)):
    role(key)
    with engine.begin() as c:
        row=checkpoint(c,approval_id)
        row["events"]=[dict(e) for e in c.execute(text(
            "SELECT * FROM approval_events WHERE approval_id=:i ORDER BY id"),dict(i=approval_id)).mappings()]
        return row

class Decision(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    event: Literal["approve","reject","simulate"]
    investigation_id:int
    action:str
    target:str
    note:str=Field(min_length=3,max_length=300)

@router.post("/approvals/{approval_id}/events")
def resume(approval_id:int,body:Decision,key:str=Security(header)):
    actor=role(key)
    if actor!=("operator" if body.event=="simulate" else "reviewer"):
        raise HTTPException(403,"Wrong role for this operation")
    with engine.begin() as c:
        row=checkpoint(c,approval_id)
        if (body.investigation_id,body.action,body.target)!=(row["investigation_id"],row["action"],row["target"]) or body.action!=ACTION:
            raise HTTPException(409,"Proposal mismatch")
        status=transition(row["status"],body.event,actor,row["expired"])
        if not status:
            raise HTTPException(409,"Expired or invalid transition")
        if body.event!="reject" and verify(c,body.investigation_id)!=body.target:
            raise HTTPException(409,"Target changed")
        if not c.scalar(text("""UPDATE approvals SET status=:s WHERE id=:i
                AND expires_at>clock_timestamp() RETURNING id"""),dict(s=status,i=approval_id)):
            raise HTTPException(409,"Expired")
        log(c,approval_id,actor,status,body.note)
        result=checkpoint(c,approval_id)
        if status=="simulated":
            result["preview"]="Would compare waiting clients and transaction age with traffic. No live queries or changes performed."
        return result
