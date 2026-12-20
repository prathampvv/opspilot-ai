"""Index only OpsPilot's 10 public runbooks in an empty Neon runbooks table."""
from getpass import getpass, GetPassWarning
from pathlib import Path
import json, math, os, sys, warnings
import httpx
from sqlalchemy import text
from setup_phase11b_v2 import validate, inspect_db, TABLES

ROOT = Path(__file__).resolve().parent
MODEL = "gemini-embedding-2"
URL = "https://generativelanguage.googleapis.com/v1beta/models/" + MODEL + ":embedContent"

def embed(client, value):
    res = client.post(URL, json={"content":{"parts":[{"text":value}]},
                                 "outputDimensionality":768})
    if res.status_code == 429:
        raise SystemExit("Gemini quota or rate limit reached. Retry later. No rows added.")
    if res.status_code != 200:
        raise SystemExit(f"Gemini HTTP {res.status_code}. Check key, model access and free quota.")
    v = res.json()["embedding"]["values"]
    if not isinstance(v,list) or len(v)!=768 or not any(v) or not all(
            type(x) in (int,float) and math.isfinite(x) for x in v):
        raise ValueError("Invalid embedding")
    return json.dumps(v)

def main():
    warnings.simplefilter("error", GetPassWarning)
    docs=json.loads((ROOT/"backend/app/runbooks.json").read_text(encoding="utf8"))
    if len(docs)!=10 or len({r[0] for r in docs})!=10:
        raise SystemExit("Expected 10 distinct demo runbooks. Review runbooks.json first.")
    raw=getpass("Direct Neon URL for opspilot (hidden): ").strip()
    target=validate(raw)
    print("Target:",target.host,"/ opspilot")
    if input("Confirm the OpsPilot endpoint by typing opspilot: ").strip()!="opspilot":
        return
    os.environ["OPSPILOT_DATABASE_URL"]=raw
    sys.path.insert(0,str(ROOT/"backend"))
    from app.db import engine
    if engine.url.host!=target.host or engine.url.database!="opspilot":
        raise SystemExit("Wrong database target.")
    tables,version=inspect_db(engine)
    if tables!=TABLES or not version:
        raise SystemExit("Unexpected schema. Verify 11B.")
    with engine.connect() as c:
        if c.scalar(text("SELECT count(*) FROM public.runbooks")):
            raise SystemExit("Runbooks table already contains data. No changes made.")
    print("Only titles and guidance in backend/app/runbooks.json and one synthetic query go to Google.")
    print("Check the file is public demo content and your Google project is on the free tier.")
    if input("Type INDEX to send that text and store the vectors in Neon: ").strip()!="INDEX":
        return
    key=getpass("Gemini API key (hidden): ").strip()
    if not key or key.startswith("postgres"):
        raise SystemExit("Expected a Gemini key.")
    data=[]
    with httpx.Client(headers={"x-goog-api-key":key},timeout=45,trust_env=False) as client:
        for code,title,body in docs:
            print("Embedding",code,flush=True)
            vec=embed(client,f"title: {title} | text: {body}")
            data.append(dict(code=code,title=title,body=body,v=vec))
        query=embed(client,"task: search result | query: PostgreSQL pool full, 100 of 100 connections active, checkout timeout")
    with engine.begin() as c:
        c.execute(text("SET LOCAL lock_timeout = '5s'"))
        c.execute(text("LOCK TABLE public.runbooks IN SHARE ROW EXCLUSIVE MODE"))
        if c.scalar(text("SELECT count(*) FROM public.runbooks")):
            raise SystemExit("Runbooks changed. Stopping without overwriting.")
        c.execute(text("INSERT INTO public.runbooks(code,title,guidance,embedding) VALUES (:code,:title,:body,CAST(:v AS vector))"),data)
        top=list(c.scalars(text("SELECT code FROM public.runbooks ORDER BY embedding <=> CAST(:q AS vector), code LIMIT 3"),{"q":query}))
        if "DB-01" not in top:
            raise SystemExit("DB-01 missing from top three. Rolled back. Results: "+str(top))
    print("Indexed 10 runbooks |", MODEL, "| 768 dimensions | top 3:",top)

if __name__=="__main__":
    try:
        main()
    except (EOFError,KeyboardInterrupt):
        sys.exit("Cancelled. Check runbook count before retrying.")
    except Exception as exc:
        sys.exit("Stopped: "+type(exc).__name__+". Keep the URL and key private.")
