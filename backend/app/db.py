from pathlib import Path
import os
from dotenv import load_dotenv
import sqlalchemy as sa
from sqlalchemy.orm import Session

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
url = sa.URL.create("postgresql+psycopg", username="opspilot",
                    password=os.getenv("OPSPILOT_PASSWORD"), host="127.0.0.1",
                    port=55432, database="opspilot")
engine = sa.create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 3})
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
