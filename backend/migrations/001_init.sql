-- ============================================================
-- 001_init.sql — base schema
-- Applied automatically by docker-compose on first start.
-- ============================================================

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;   -- for keyword/fuzzy hybrid search

-- ------------------------------------------------------------
-- STRUCTURED DATA  (SQL side of the project)
-- ------------------------------------------------------------

CREATE TABLE categories (
    id          SERIAL PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE,
    slug        TEXT NOT NULL UNIQUE
);

CREATE TABLE brands (
    id          SERIAL PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE,
    slug        TEXT NOT NULL UNIQUE
);

CREATE TABLE products (
    id              SERIAL PRIMARY KEY,
    sku             TEXT UNIQUE NOT NULL,
    name            TEXT NOT NULL,
    category_id     INT REFERENCES categories(id) ON DELETE SET NULL,
    brand_id        INT REFERENCES brands(id)     ON DELETE SET NULL,
    price           NUMERIC(12,2) NOT NULL CHECK (price >= 0),
    discount_pct    NUMERIC(5,2)  NOT NULL DEFAULT 0 CHECK (discount_pct BETWEEN 0 AND 100),
    stock           INT           NOT NULL DEFAULT 0 CHECK (stock >= 0),
    rating          NUMERIC(3,2)  DEFAULT 0 CHECK (rating BETWEEN 0 AND 5),
    review_count    INT           NOT NULL DEFAULT 0,
    image_url       TEXT,
    -- Machine-comparable specs. Comparison logic reads THIS, never the LLM's memory.
    specs           JSONB         NOT NULL DEFAULT '{}'::jsonb,
    is_active       BOOLEAN       NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ   NOT NULL DEFAULT now()
);

CREATE INDEX idx_products_category ON products(category_id);
CREATE INDEX idx_products_brand    ON products(brand_id);
CREATE INDEX idx_products_price    ON products(price);
CREATE INDEX idx_products_specs    ON products USING GIN (specs);
CREATE INDEX idx_products_name_trgm ON products USING GIN (name gin_trgm_ops);

CREATE TABLE customers (
    id         SERIAL PRIMARY KEY,
    name       TEXT NOT NULL,
    email      TEXT UNIQUE NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE orders (
    id          SERIAL PRIMARY KEY,
    customer_id INT REFERENCES customers(id) ON DELETE CASCADE,
    product_id  INT REFERENCES products(id)  ON DELETE RESTRICT,
    quantity    INT NOT NULL DEFAULT 1 CHECK (quantity > 0),
    unit_price  NUMERIC(12,2) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE reviews (
    id          SERIAL PRIMARY KEY,
    product_id  INT REFERENCES products(id) ON DELETE CASCADE,
    author      TEXT,
    rating      INT CHECK (rating BETWEEN 1 AND 5),
    body        TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_reviews_product ON reviews(product_id);

-- ------------------------------------------------------------
-- UNSTRUCTURED DATA  (Vector side of the project)
-- One row = one embeddable chunk of text about a product.
-- ------------------------------------------------------------

CREATE TABLE document_chunks (
    id            BIGSERIAL PRIMARY KEY,
    product_id    INT REFERENCES products(id) ON DELETE CASCADE,
    -- TEXT + CHECK rather than an ENUM: adding a new source type later is a one-line
    -- change instead of an ALTER TYPE migration, and it avoids enum/text cast errors.
    source        TEXT NOT NULL CHECK (source IN (
                      'description','specification','feature','review',
                      'faq','warranty','manual')),
    content       TEXT NOT NULL,
    -- SHA-256 of content. If unchanged we skip re-embedding => saves money.
    content_hash  TEXT NOT NULL,
    token_estimate INT,
    embedding     VECTOR(1536),
    metadata      JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (product_id, source, content_hash)
);

CREATE INDEX idx_chunks_product ON document_chunks(product_id);
CREATE INDEX idx_chunks_source  ON document_chunks(source);
-- Approximate nearest-neighbour index. Cosine distance matches our embedding model.
CREATE INDEX idx_chunks_embedding ON document_chunks
    USING hnsw (embedding vector_cosine_ops);

-- ------------------------------------------------------------
-- CHAT MEMORY  (conversation history persists across restarts)
-- ------------------------------------------------------------

CREATE TABLE chat_sessions (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title       TEXT,
    -- Rolling summary of older turns, so we never send the whole thread to the LLM.
    summary     TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE chat_messages (
    id           BIGSERIAL PRIMARY KEY,
    session_id   UUID REFERENCES chat_sessions(id) ON DELETE CASCADE,
    role         TEXT NOT NULL CHECK (role IN ('user','assistant','tool','system')),
    content      TEXT NOT NULL,
    -- Which tools ran and which products were retrieved for this turn (RULE 5: traceability)
    tool_calls   JSONB NOT NULL DEFAULT '[]'::jsonb,
    sources      JSONB NOT NULL DEFAULT '[]'::jsonb,
    image_path   TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_messages_session ON chat_messages(session_id, created_at);

-- ------------------------------------------------------------
-- COST VISIBILITY
-- ------------------------------------------------------------

CREATE TABLE ai_call_logs (
    id             BIGSERIAL PRIMARY KEY,
    session_id     UUID REFERENCES chat_sessions(id) ON DELETE SET NULL,
    purpose        TEXT NOT NULL,          -- 'chat' | 'embedding' | 'vision' | 'summary'
    model          TEXT NOT NULL,
    prompt_tokens  INT,
    completion_tokens INT,
    latency_ms     INT,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
