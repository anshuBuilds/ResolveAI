from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute("""
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE users(id serial PRIMARY KEY,email text UNIQUE NOT NULL,password_hash text NOT NULL,created_at timestamptz DEFAULT now());
CREATE TABLE sessions(token text PRIMARY KEY, user_id int NOT NULL REFERENCES users ON DELETE CASCADE,csrf text NOT NULL, expires timestamptz NOT NULL);
CREATE INDEX sessions_exp ON sessions(expires);
CREATE TABLE projects(id serial PRIMARY KEY,user_id int NOT NULL REFERENCES users ON DELETE CASCADE,
 name text NOT NULL,language text NOT NULL,environment text NOT NULL,repository text,archived boolean DEFAULT false NOT NULL,created_at timestamptz DEFAULT now(), UNIQUE(user_id,name));
CREATE TABLE incidents(id serial PRIMARY KEY,project_id int NOT NULL REFERENCES projects ON DELETE CASCADE,title text NOT NULL,
 description text NOT NULL,environment text NOT NULL, severity text CHECK(severity IN ('Critical','High','Medium','Low')) NOT NULL,
 service text NOT NULL, occurred_at timestamptz NOT NULL, window_minutes int NOT NULL CHECK(window_minutes>0),repository text,
 status text NOT NULL DEFAULT 'Open' CHECK(status IN ('Open','Investigating','Investigated','Resolved')),created_at timestamptz DEFAULT now());
CREATE INDEX incident_project ON incidents(project_id,occurred_at DESC);
CREATE TABLE investigations(id serial PRIMARY KEY,incident_id int NOT NULL REFERENCES incidents ON DELETE CASCADE, mode text NOT NULL,status text NOT NULL CHECK(status IN ('queued','running','completed','partial','cancelled','failed')),request_key text,created_at timestamptz DEFAULT now(),started_at timestamptz,finished_at timestamptz, UNIQUE(incident_id,request_key));
CREATE UNIQUE INDEX active_run ON investigations(incident_id) WHERE status IN ('queued','running');
CREATE TABLE confirmed_resolutions(incident_id int PRIMARY KEY REFERENCES incidents ON DELETE CASCADE,diagnosis text NOT NULL, resolution text NOT NULL,confirmed_at timestamptz DEFAULT now());
""")


def downgrade():
    op.execute(
        "DROP TABLE investigations, confirmed_resolutions, incidents, projects, sessions, users"
    )
