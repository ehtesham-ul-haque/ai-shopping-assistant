# Phase Plan

Work one phase at a time. **Stop at each checkpoint and wait for approval** before
starting the next. Each phase ends with something you can actually run and see.

---

## Phase 0 — Environment (½ day)

- [ ] `cp .env.example .env`, add your OpenRouter key
- [ ] `docker compose up -d` (Postgres + pgvector + Adminer)
- [ ] `pip install -r backend/requirements.txt`
- [ ] `uvicorn app.main:app --reload` from `backend/`
- [ ] `GET /health` returns `pgvector: ok` and `openrouter_key: set`

**Checkpoint:** health endpoint green. Nothing AI has happened yet — that is correct.

---

## Phase 1 — SQL foundation (2–3 days)

- [ ] `python -m scripts.seed` loads the sample catalogue
- [ ] `GET /api/products` filtering by category, brand, price works
- [ ] `POST /api/products/compare` returns an exact spec table
- [ ] Expand `data/products.json` to 60–100 products across 4–5 categories

**Checkpoint:** you can query the catalogue with plain SQL and no AI at all.
This proves the structured half works before adding intelligence on top.

**Deliberately skipped:** authentication, admin UI, image upload for products.
They teach nothing about AI and will eat a week.

---

## Phase 2 — Embeddings and semantic search (3–4 days)

- [ ] `python -m scripts.ingest` chunks, embeds and stores vectors
- [ ] Re-running it prints "nothing new to embed" (hash caching works)
- [ ] `POST /api/search/semantic` returns sensible results for "good for programming"
- [ ] The same query in Bengali returns comparable results
- [ ] `POST /api/search/hybrid` combines a price filter with meaning
- [ ] Write `eval/run_eval.py` and get a baseline recall number

**Checkpoint:** show side by side — keyword search for "laptop" vs semantic search for
"প্রোগ্রামিং করার জন্য ল্যাপটপ". That contrast is the demo that makes the project land.

---

## Phase 3 — Chat, memory and the router (4–5 days)

- [ ] `POST /api/chat` answers with tool calling
- [ ] `tools_used` in the response shows which tool fired and why
- [ ] Follow-up questions work: "show me laptops" then "which is lighter?"
- [ ] Restart the server; `GET /api/chat/sessions/{id}/messages` still returns history
- [ ] Rolling summary kicks in past 20 messages
- [ ] Routing accuracy above 80% on `eval/golden_questions.json`
- [ ] Build the Next.js chat UI (see `frontend/README.md`)

**Checkpoint:** the conversation is genuinely stateful and every answer shows its sources.

---

## Phase 4 — Vision search (2–3 days)

- [ ] `POST /api/vision/search` accepts an upload and returns structured analysis
- [ ] Category pre-filter narrows before the vector step
- [ ] Frontend shows the analysis JSON next to the matches, so the pipeline is visible
- [ ] Graceful handling when the image is not a product

**Checkpoint:** upload a shoe photo, get shoes. Upload a photo of a tree, get a
sensible "this is not a product I stock" rather than random results.

---

## Phase 5 — Synthesis features and polish (3–4 days)

- [ ] Review summarisation — map-reduce over reviews, not one giant prompt
- [ ] "Buying guide" mode for open-ended needs
- [ ] A pipeline visualisation panel: query -> tools -> chunks -> answer
- [ ] Token/cost dashboard reading from `ai_call_logs`
- [ ] README with screenshots and a short demo script

**Checkpoint:** a stranger can clone the repo, add a key, and have it running in
under ten minutes.

---

## Total: roughly 3 weeks of evening work

If time is short, cut Phase 5 first and Phase 4 second. Phases 1–3 alone already
demonstrate SQL + vectors + embeddings + RAG + tool routing + memory, which is the
core of the promise.
