from alembic import op

revision = "005"
down_revision = "004"


def upgrade():
    op.execute("""
CREATE TABLE evaluation_runs(id serial PRIMARY KEY,user_id int NOT NULL REFERENCES users ON DELETE CASCADE,mode text NOT NULL,strategy text NOT NULL,config jsonb NOT NULL,metrics jsonb NOT NULL,created_at timestamptz DEFAULT now());
CREATE INDEX eval_owner ON evaluation_runs(user_id,id DESC);
CREATE TABLE evaluation_case_results(run_id int REFERENCES evaluation_runs ON DELETE CASCADE,case_id text, result jsonb NOT NULL,PRIMARY KEY(run_id,case_id));
""")


def downgrade():
    op.execute("DROP TABLE evaluation_case_results,evaluation_runs")
