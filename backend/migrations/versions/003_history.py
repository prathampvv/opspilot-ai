from alembic import op

revision = "003"
down_revision = "002"

def upgrade():
    op.execute("""CREATE TABLE investigations (
        id BIGSERIAL PRIMARY KEY,
        incident_id INTEGER NOT NULL REFERENCES incidents(id) ON DELETE RESTRICT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        report JSONB NOT NULL)""")
    op.execute("CREATE INDEX investigations_history ON investigations(incident_id,id DESC)")

def downgrade():
    op.drop_table("investigations")
