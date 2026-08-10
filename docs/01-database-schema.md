# Database Schema

Full DDL: `backend/migrations/001_init.sql`

## The dividing line

The single most important schema decision:

| Goes in SQL columns | Goes in pgvector |
|---|---|
| price, discount, stock, rating | description prose |
| brand, category (as FKs) | feature explanations |
| review count, timestamps | specification narrative |
| `specs` JSONB (machine-comparable values) | FAQ question/answer pairs |
| | individual review texts |
| | warranty terms, manual excerpts |

Note that specifications appear on **both** sides, deliberately and for different jobs:

- `products.specs` JSONB — exact values, used for comparison tables and filtering.
  `{"ram_gb": 16, "battery_mah": 5500}`
- A `specification` chunk in `document_chunks` — the same facts as readable prose,
  so a semantic question like "কোন ফোনে বড় ব্যাটারি?" can find it.

This duplication is intentional. Comparison must be exact; discovery must be fuzzy.

## Tables

**Structured**: `categories`, `brands`, `products`, `customers`, `orders`, `reviews`

**Vector**: `document_chunks`
- `source` — an enum tagging where the text came from, so search can be restricted
  ("only look in FAQs")
- `content_hash` — SHA-256 of the text. Re-running ingest skips unchanged chunks,
  which is the difference between paying once and paying every time.
- `embedding VECTOR(1536)` — must match `EMBEDDING_DIM` in `.env`. Changing the
  embedding model means changing this column and re-embedding everything.

**Memory**: `chat_sessions`, `chat_messages`
- `chat_sessions.summary` holds a rolling compression of older turns
- `chat_messages.tool_calls` and `.sources` make every answer auditable

**Cost**: `ai_call_logs` — token counts per call so spend is visible, not a surprise.

## Indexes worth understanding

```sql
CREATE INDEX idx_chunks_embedding ON document_chunks
    USING hnsw (embedding vector_cosine_ops);
```

HNSW is an approximate nearest-neighbour index: it trades a small amount of recall for
a large speed gain. `vector_cosine_ops` must match the distance operator used in
queries (`<=>`). Mismatching them silently disables the index.
