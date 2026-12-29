from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute("""
CREATE TABLE investigation_events(id bigserial PRIMARY KEY, investigation_id int REFERENCES investigations ON DELETE CASCADE NOT NULL,kind text NOT NULL,detail text NOT NULL,created_at timestamptz DEFAULT now());
CREATE INDEX replay ON investigation_events(investigation_id,id);
CREATE TABLE tool_executions(id serial PRIMARY KEY,investigation_id int NOT NULL REFERENCES investigations ON DELETE CASCADE,name text NOT NULL,args jsonb NOT NULL,duration_ms int NOT NULL,success boolean NOT NULL,created_at timestamptz DEFAULT now(),result jsonb NOT NULL);
CREATE INDEX tool_run ON tool_executions(investigation_id);
CREATE TABLE evidence(investigation_id int REFERENCES investigations ON DELETE CASCADE,code text,source jsonb NOT NULL,PRIMARY KEY(investigation_id,code));
CREATE TABLE investigation_reports(investigation_id int PRIMARY KEY REFERENCES investigations ON DELETE CASCADE,report jsonb NOT NULL,metrics jsonb NOT NULL,created_at timestamptz DEFAULT now());
""")


def downgrade():
    op.execute(
        "DROP TABLE investigation_reports,evidence,tool_executions,investigation_events"
    )
