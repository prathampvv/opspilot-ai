from alembic import op

revision="004"
down_revision="003"

def upgrade():
    op.execute("""CREATE TABLE approvals (
        id BIGSERIAL PRIMARY KEY,
        investigation_id BIGINT NOT NULL UNIQUE REFERENCES investigations(id),
        action TEXT NOT NULL CHECK(action='simulate_pool_diagnostics_v1'),
        target TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected','simulated')),
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        expires_at TIMESTAMPTZ NOT NULL DEFAULT now()+interval '24 hours')""")
    op.execute("""CREATE TABLE approval_events (
        id BIGSERIAL PRIMARY KEY, approval_id BIGINT NOT NULL REFERENCES approvals(id),
        actor TEXT NOT NULL, event TEXT NOT NULL, note TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now())""")

def downgrade():
    op.drop_table("approval_events")
    op.drop_table("approvals")
