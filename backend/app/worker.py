"""One worker per database. Redis wakes it; PostgreSQL retains and reconciles work."""
from time import sleep,perf_counter
import json
import redis
from fastapi import HTTPException
from sqlalchemy import text
from .db import engine
from .jobs import queue,KEY
from .pipeline import graph
from .job_policy import MAX_ATTEMPTS,retry_delay

def claim(c):
    with c.begin():
        job=c.execute(text("""UPDATE investigation_jobs SET status='running',
          attempts=attempts+1,error=NULL WHERE id=(
          SELECT id FROM investigation_jobs WHERE status='queued' AND available_at<=now()
          ORDER BY available_at,created_at FOR UPDATE SKIP LOCKED LIMIT 1)
          RETURNING id,incident_id,logs,attempts""")).mappings().first()
        if job is None:
            return None,None
        item=c.execute(text("SELECT * FROM incidents WHERE id=:i"),
                       dict(i=job["incident_id"])).mappings().one()
        return dict(job),dict(item)

def execute(c,job,item):
    print("Running",job["id"],"attempt",job["attempts"],flush=True)
    start=perf_counter()
    try:
        state=graph.invoke({"incident":item,"logs":job["logs"]})
        report={k:state[k] for k in ("triage","rag","decision")}
        report.update(elapsed_ms=round(1000*(perf_counter()-start)),reported_severity=item["severity"],
                      input_truncated=len(job["logs"])>1200 or len(item["description"])>900)
        payload=json.dumps(report)
    except Exception as exc:
        code=exc.status_code if isinstance(exc,HTTPException) else None
        delay=retry_delay(job["attempts"],code)
        reason=exc.detail if code else type(exc).__name__
        status="queued" if delay else "failed"
        with c.begin():
            c.execute(text("""UPDATE investigation_jobs SET status=:s,error=:e,
                available_at=now()+make_interval(secs => :delay),
                finished_at=CASE WHEN :s='failed' THEN now() END,
                logs=CASE WHEN :s='failed' THEN '' ELSE logs END WHERE id=:j"""),
                dict(s=status,e=str(reason)[:300],delay=delay or 0,j=job["id"]))
        print(status,reason,flush=True)
        return
    with c.begin():
        i=c.scalar(text("""INSERT INTO investigations(incident_id,report)
          VALUES (:i,CAST(:r AS jsonb)) RETURNING id"""),dict(i=item["id"],r=payload))
        c.execute(text("""UPDATE investigation_jobs SET status='completed',logs='',
            investigation_id=:i,finished_at=now() WHERE id=:j"""),dict(i=i,j=job["id"]))
    print("Completed",job["id"],"investigation",i,flush=True)

def main():
    with engine.connect() as c:
        if not c.scalar(text("SELECT pg_try_advisory_lock(710042)")):
            raise SystemExit("An OpsPilot worker is already running.")
        c.commit()
        try:
            with c.begin():
                c.execute(text("""UPDATE investigation_jobs SET
                  status=CASE WHEN attempts>=:max THEN 'failed' ELSE 'queued' END,
                  error='Worker interrupted',available_at=now(),
                  logs=CASE WHEN attempts>=:max THEN '' ELSE logs END,
                  finished_at=CASE WHEN attempts>=:max THEN now() END
                  WHERE status='running'"""),dict(max=MAX_ATTEMPTS))
            print("OpsPilot worker ready",flush=True)
            while True:
                job,item=claim(c)
                if job:
                    execute(c,job,item)
                    continue
                try:
                    queue.blpop(KEY,timeout=5)
                except redis.RedisError:
                    sleep(5)
        finally:
            c.invalidate()

if __name__=="__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Worker stopped")
