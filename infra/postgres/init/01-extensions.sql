-- Runs once when the Postgres volume is first initialised.
-- Alembic also ensures the extension exists, so this is a convenience only.
CREATE EXTENSION IF NOT EXISTS vector;
