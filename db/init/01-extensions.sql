-- Runs once, when the database is first created.
-- pgvector adds the `vector` column type and similarity search (used for code embeddings in Step 4).
CREATE EXTENSION IF NOT EXISTS vector;
