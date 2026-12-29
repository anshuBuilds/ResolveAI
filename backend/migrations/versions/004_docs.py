from alembic import op

revision = "004"
down_revision = "003"


def upgrade():
    op.execute("""
CREATE TABLE documents(id serial PRIMARY KEY,project_id int NOT NULL REFERENCES projects ON DELETE CASCADE,name text NOT NULL,version int DEFAULT 1 NOT NULL,content_hash text NOT NULL,model text NOT NULL,dimensions int NOT NULL CHECK(dimensions>0),status text NOT NULL DEFAULT 'processing' CHECK(status IN ('processing','failed','ready')),created_at timestamptz DEFAULT now(),UNIQUE(project_id,content_hash));
CREATE TABLE document_chunks(id serial PRIMARY KEY,document_id int NOT NULL REFERENCES documents ON DELETE CASCADE,idx int NOT NULL,page int,heading text,body text NOT NULL,embedding vector NOT NULL,terms tsvector GENERATED ALWAYS AS (to_tsvector('simple',body)) STORED,UNIQUE(document_id,idx));
CREATE INDEX chunk_terms ON document_chunks USING gin(terms);
""")


def downgrade():
    op.execute("DROP TABLE document_chunks,documents")
