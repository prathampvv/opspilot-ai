from datetime import datetime
from typing import Literal, Annotated
from fastapi import FastAPI, Depends, HTTPException, Query
from pydantic import BaseModel, Field, ConfigDict
import sqlalchemy as sa
from sqlalchemy.orm import Session
from .db import incidents as table, session

app = FastAPI(title="OpsPilot API", version="0.2.0")
DB = Annotated[Session, Depends(session)]
Status = Literal["open", "investigating", "resolved"]

class IncidentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=150)
    service: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=10000)
    severity: Literal["low", "medium", "high", "critical"]

class Incident(IncidentCreate):
    id: int
    status: Status
    created_at: datetime

class StatusChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Status

@app.get("/health")
def health():
    return {"status":"ok", "service":"opspilot", "version":app.version}

@app.get("/ready")
def ready(db: DB):
    try:
        db.execute(sa.select(table).limit(0))
    except sa.exc.SQLAlchemyError:
        raise HTTPException(503, "Database or incidents table unavailable")
    return {"database":"ready"}

def one(db, statement):
    row = db.execute(statement).mappings().first()
    if row is None:
        raise HTTPException(404, "Incident not found")
    return Incident.model_validate(row)

@app.post("/incidents", status_code=201)
def create(data: IncidentCreate, db: DB) -> Incident:
    item = one(db, table.insert().values(**data.model_dump()).returning(table))
    db.commit()
    return item

@app.get("/incidents")
def listing(db: DB, status: Status | None = None,
            limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)) -> list[Incident]:
    query = sa.select(table).order_by(table.c.id.desc()).limit(limit).offset(offset)
    if status:
        query = query.where(table.c.status == status)
    return [Incident.model_validate(row) for row in db.execute(query).mappings()]

@app.get("/incidents/{incident_id}")
def get(incident_id: int, db: DB) -> Incident:
    return one(db, sa.select(table).where(table.c.id == incident_id))

@app.patch("/incidents/{incident_id}")
def update(incident_id: int, data: StatusChange, db: DB) -> Incident:
    item = one(db, table.update().where(table.c.id == incident_id)
               .values(status=data.status).returning(table))
    db.commit()
    return item

@app.delete("/incidents/{incident_id}", status_code=204)
def delete(incident_id: int, db: DB):
    try:
        one(db, table.delete().where(table.c.id == incident_id).returning(table))
    except sa.exc.IntegrityError:
        db.rollback()
        raise HTTPException(409, "Cannot delete an incident with investigation history.")
    db.commit()


from .investigation import Input, Report, investigate

@app.post("/incidents/{incident_id}/investigate", response_model=Report, tags=["AI"])
def investigate_incident(incident_id: int, db: DB, body: Input | None = None):
    snapshot = get(incident_id, db).model_dump(mode="json")
    db.close()  # Release the connection before local inference.
    return investigate(snapshot, body.logs if body else "")


from . import knowledge

@app.get("/runbooks/search", tags=["Knowledge"])
def search_runbooks(q: str = Query(min_length=3,max_length=500)):
    with knowledge.gate:
        return knowledge.search(q)

@app.post("/incidents/{incident_id}/rag", tags=["Knowledge"])
def investigate_with_runbooks(incident_id: int, db: DB, body: Input | None = None):
    snapshot = get(incident_id, db).model_dump(mode="json")
    db.close()
    return knowledge.grounded(snapshot, body.logs if body else "")

from .pipeline import router as investigation_router
app.include_router(investigation_router)

from .approvals import router as approval_router
app.include_router(approval_router)

from .jobs import router as jobs_router
app.include_router(jobs_router)

from .operations import router as operations_router
app.include_router(operations_router)

from .metrics import install as install_metrics
from .operations import operations as operations_snapshot
install_metrics(app, operations_snapshot)
