"""One-time OpsPilot Neon setup. No credentials written to disk."""
from pathlib import Path
from getpass import getpass, GetPassWarning
import sys, os, re, warnings
from sqlalchemy import text
from sqlalchemy.engine import make_url

BACKEND = Path(__file__).resolve().parent / "backend"
TABLES = {"incidents", "runbooks", "investigations", "approvals", "approval_events", "investigation_jobs", "alembic_version"}

def validate(raw):
    u = make_url(raw)
    if (u.drivername not in ("postgresql","postgresql+psycopg") or
        not re.fullmatch(r"ep-[a-z0-9-]+(?:[.][a-z0-9-]+)+[.]neon[.]tech",u.host or "") or
        "-pooler." in u.host or u.database != "opspilot" or
        not u.username or not u.password or u.port not in (None,5432) or
        u.query.get("sslmode") not in ("require","verify-full","verify-ca") or
        set(u.query)-{"sslmode","channel_binding"}):
        raise ValueError
    return u

def inspect_db(engine):
    with engine.connect() as c:
        # Neon terminates TLS at its proxy. Inspect the client socket via libpq.
        pgconn = c.connection.driver_connection.pgconn
        tls = pgconn.ssl_in_use
        if callable(tls):
            tls = tls()
        if tls != 1:
            raise SystemExit("Stopped: client TLS is inactive. No migration attempted.")
        print("Client TLS: active")
        if c.scalar(text("SELECT current_database()")) != "opspilot":
            raise SystemExit("Stopped: connected database is not opspilot.")
        print("Database: opspilot")
        names=set(c.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname='public'")))
        vector=c.scalar(text("SELECT extversion FROM pg_extension WHERE extname='vector'"))
        if not c.scalar(text("SELECT EXISTS(SELECT 1 FROM pg_available_extensions WHERE name='vector')")):
            raise SystemExit("pgvector is unavailable. No migration attempted.")
        return names,vector

def main():
    if not (BACKEND/'alembic.ini').is_file() or 'OPSPILOT_DATABASE_URL' not in (BACKEND/'app/db.py').read_text(encoding='utf8'):
        raise SystemExit("Place this file in the OpsPilot root after applying 11A.")
    warnings.simplefilter("error", GetPassWarning)
    raw=getpass("Paste the direct Neon URL for database opspilot (hidden): ").strip()
    try:
        u=validate(raw)
    except Exception:
        raise SystemExit("Check the direct Neon URL, database name opspilot and sslmode. No change made.")
    print("Confirm this endpoint belongs to your NEW OpsPilot project:",u.host)
    if input("Type opspilot to connect: ").strip()!="opspilot":
        return
    os.environ["OPSPILOT_DATABASE_URL"]=raw
    sys.path.insert(0,str(BACKEND))
    os.chdir(BACKEND)
    from app.db import engine
    from alembic import command
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    if engine.url.host!=u.host or engine.url.database!="opspilot":
        raise SystemExit("Unexpected database target.")
    cfg=Config(str(BACKEND/'alembic.ini'))
    head=ScriptDirectory.from_config(cfg).get_current_head()
    names,vector=inspect_db(engine)
    print("TLS connected. Public tables:",len(names))
    if not names:
        if input("Type MIGRATE to install OpsPilot tables and pgvector: ").strip()!="MIGRATE":
            return
        command.upgrade(cfg,"head")
        names,vector=inspect_db(engine)
    if names!=TABLES or not vector:
        raise SystemExit("Unexpected schema. No further changes. Check the selected database.")
    with engine.connect() as c:
        rev=c.execute(text("SELECT version_num FROM public.alembic_version")).scalar_one()
        if rev!=head:
            raise SystemExit("Existing schema differs from local head. Review before upgrading.")
        c.execute(text("SELECT '[1,2]'::vector")).first()
    print("Verified opspilot | TLS active | pgvector",vector,"| Alembic",rev,"| tables",len(names))

if __name__=="__main__":
    try:
        main()
    except (KeyboardInterrupt,EOFError):
        sys.exit("Cancelled. Rerun to verify status.")
    except Exception as error:
        sys.exit("Setup stopped ("+type(error).__name__+"). Check dependencies, network and credentials. Do not share the URL.")
