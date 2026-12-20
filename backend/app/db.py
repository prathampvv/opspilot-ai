from pathlib import Path
import os
from dotenv import load_dotenv
import sqlalchemy as sa
from sqlalchemy.orm import Session

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
def database_url(remote):
    if remote is None:
        if os.getenv("RENDER") == "true":
            raise RuntimeError("Set OPSPILOT_DATABASE_URL on Render")
        return sa.URL.create("postgresql+psycopg", username="opspilot",
                             password=os.getenv("OPSPILOT_PASSWORD"), host="127.0.0.1",
                             port=55432, database="opspilot")
    try:
        parsed = sa.engine.make_url(remote.strip())
        if (parsed.drivername not in ("postgresql", "postgresql+psycopg", "postgres")
                or not all((parsed.host, parsed.database, parsed.username, parsed.password))
                or parsed.query.get("sslmode") not in ("require", "verify-ca", "verify-full")
                or set(parsed.query) - {"sslmode", "channel_binding"}):
            raise ValueError
        return parsed.set(drivername="postgresql+psycopg")
    except (ValueError, sa.exc.ArgumentError):
        raise ValueError("Invalid OPSPILOT_DATABASE_URL. Use a PostgreSQL URL with TLS.") from None


remote_url = os.getenv("OPSPILOT_DATABASE_URL")
url = database_url(remote_url)
pool_options = {"pool_size": 3, "max_overflow": 1} if remote_url else {}
engine = sa.create_engine(url, pool_pre_ping=True, **pool_options,
                          connect_args={"connect_timeout": 15 if remote_url else 3})
metadata = sa.MetaData()
incidents = sa.Table(
    "incidents", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("title", sa.String(150), nullable=False),
    sa.Column("service", sa.String(80), nullable=False),
    sa.Column("description", sa.Text, nullable=False),
    sa.Column("severity", sa.String(12), nullable=False),
    sa.Column("status", sa.String(20), nullable=False, server_default="open"),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
)

def session():
    with Session(engine) as db:
        yield db
