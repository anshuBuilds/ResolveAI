from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.execute("""
CREATE TABLE log_entries(id bigserial PRIMARY KEY,incident_id int NOT NULL REFERENCES incidents ON DELETE CASCADE,
 timestamp timestamptz,level text NOT NULL,service text,exception text,message text NOT NULL,trace_id text,
 correlation_id text,thread text,logger text,stack text,fingerprint text NOT NULL);
CREATE INDEX log_window ON log_entries(incident_id,timestamp);
CREATE INDEX log_groups ON log_entries(incident_id,level,exception,fingerprint);
""")


def downgrade():
    op.execute("DROP TABLE log_entries")
