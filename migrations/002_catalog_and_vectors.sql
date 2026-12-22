-- 002_catalog_and_vectors.sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS catalog_items (
    item_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL REFERENCES tenants(tenant_id),
    sku TEXT NOT NULL,
    item_type TEXT NOT NULL,
    title TEXT NOT NULL,
    price_cents BIGINT NOT NULL CHECK (price_cents >= 0),
    search_tsv TSVECTOR
);

CREATE TABLE IF NOT EXISTS catalog_embeddings (
    item_id TEXT PRIMARY KEY REFERENCES catalog_items(item_id) ON DELETE CASCADE,
    model_name TEXT NOT NULL,
    dims INT NOT NULL CHECK (dims = 384),
    embedding vector(384) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_catalog_embeddings_hnsw
    ON catalog_embeddings USING hnsw (embedding vector_cosine_ops);
