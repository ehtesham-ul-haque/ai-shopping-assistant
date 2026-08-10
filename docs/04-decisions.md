# Decision Log

Short records of *why* things are the way they are. Add to this file whenever an
architectural choice is made, so future-you does not undo it by accident.

---

## D1 — OpenRouter as the single AI provider

**Decision:** All chat, vision and embedding calls go through OpenRouter.

**Why:** One API key, one billing account, one client module. OpenRouter now exposes an
OpenAI-compatible `/embeddings` endpoint alongside `/chat/completions`, so a separate
OpenAI account is unnecessary. Model swaps become a one-line `.env` change.

**Trade-off:** A small margin over direct provider pricing, and dependence on one
gateway. Acceptable for a learning project; revisit if this ever goes to production.

---

## D2 — Kimi K2.5 for both chat and vision

**Decision:** `moonshotai/kimi-k2.5` handles conversation, tool calling and image
understanding.

**Why:** It is natively multimodal and cheap at roughly $0.375 per million input tokens
and $2.025 per million output tokens. Kimi K3 costs around $3/$15 per million — eight
times more for capability this project does not need. One model for both jobs also
means one prompt style and one code path.

**Trade-off:** If tool-calling accuracy turns out to be weak, the fallback is to route
just the tool-selection step to a stronger model while keeping K2.5 for vision.

---

## D3 — `openai/text-embedding-3-small`, not `bge-small-en-v1.5`

**Decision:** Multilingual embedding model.

**Why:** The user asks questions in Bengali. English-only embedding models silently
destroy retrieval quality for non-English queries — the search returns results, they
are just wrong, which is the worst kind of bug. Cost is negligible at about $0.02 per
million tokens; embedding 500 products costs well under one cent.

**Trade-off:** Slightly weaker on pure-English benchmarks than a dedicated English
model. Irrelevant here.

---

## D4 — pgvector inside the main Postgres, not a separate vector database

**Decision:** Vectors live in the same database as the products.

**Why:** A vector hit joins to its product row with a plain SQL `JOIN`. With a separate
Chroma or Pinecone instance, every search needs an application-level second lookup, plus
a second service to run, back up and keep in sync. At 500 products the performance
argument for a dedicated vector DB does not apply.

---

## D5 — Comparison is deterministic, never generated

**Decision:** `compare_products()` builds the spec table in Python from `products.specs`.
The LLM only narrates it.

**Why:** LLMs hallucinate specification numbers with total confidence. In a shopping
context a wrong battery capacity is a real harm. Separating "get the facts" from
"explain the facts" is the single most transferable lesson in the project.

---

## D6 — No authentication in v1

**Decision:** No login, no user accounts.

**Why:** Auth teaches nothing about AI and reliably consumes a week. Chat sessions are
identified by a UUID stored client-side, which is sufficient for a local demo.

**Revisit if:** the project is ever deployed publicly.

---

## D7 — No LangChain or LlamaIndex

**Decision:** Plain `httpx` and plain SQL.

**Why:** A framework would reduce the RAG pipeline to configuration, hiding exactly the
mechanics this project exists to demonstrate. The explicit version is perhaps 150 lines
longer and infinitely more instructive.
