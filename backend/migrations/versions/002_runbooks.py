from alembic import op

revision = "002"
down_revision = "001"

def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("""CREATE TABLE runbooks (
        code text PRIMARY KEY, title text NOT NULL, guidance text NOT NULL,
        embedding vector(768) NOT NULL)""")

def downgrade():
    op.drop_table("runbooks")
