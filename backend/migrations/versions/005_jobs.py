from alembic import op

revision="005"
down_revision="004"

def upgrade():
    op.execute("""CREATE TABLE investigation_jobs (
        id uuid PRIMARY KEY, incident_id integer NOT NULL REFERENCES incidents(id),
        logs text NOT NULL, status text NOT NULL DEFAULT 'queued'
          CHECK(status IN ('queued','running','completed','failed')),
        attempts integer NOT NULL DEFAULT 0, error text,
        investigation_id bigint UNIQUE REFERENCES investigations(id),
        created_at timestamptz NOT NULL DEFAULT now(),
        available_at timestamptz NOT NULL DEFAULT now(),
        finished_at timestamptz)""")
    op.execute("""CREATE UNIQUE INDEX one_active_job ON investigation_jobs(incident_id)
                  WHERE status IN ('queued','running')""")

def downgrade():
    op.drop_table("investigation_jobs")
