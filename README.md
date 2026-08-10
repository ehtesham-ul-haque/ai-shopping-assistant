# AI Shopping Assistant

An intelligent product discovery system that demonstrates how **SQL, vector search,
embeddings, RAG, vision AI and an LLM** work together to solve one real problem.

Ask in plain Bengali or English. Or just upload a photo.

```
"প্রোগ্রামিং করার জন্য ল্যাপটপ চাই, বাজেট ১ লাখ"
        -> LLM decides: price is a fact (SQL), "for programming" is a meaning (vectors)
        -> filters in SQL, ranks by meaning, answers with sources attached
```

> This is a **learning project**, not a shop. There is no checkout, no login, no
> payment. Every feature exists to demonstrate one AI concept. See `CLAUDE.md`.

All five build phases are complete — SQL foundation, semantic search, chat + router
+ memory, vision search, and the polish items below (review summaries, buying guide
mode, cost dashboard).

---

## What it demonstrates

| | |
|---|---|
| SQL schema design with real constraints | Embedding pipeline with cost-aware caching |
| pgvector storage + cosine similarity search | RAG grounded in retrieved evidence |
| **LLM tool-calling as a data-source router** | Vision -> structured attributes -> search |
| Persistent, summarised chat memory | An evaluation harness that proves it works |
| Map-reduce review summarisation | Per-call cost logging you can actually query |

---

## Stack

Python 3.11+ (built and tested on 3.12) · FastAPI · PostgreSQL 16 + pgvector ·
Next.js 16 (App Router) · OpenRouter

| Purpose | Model | Approx. cost |
|---|---|---|
| Chat, reasoning, tool calling | `moonshotai/kimi-k2.5` | ~$0.375 / M input |
| Vision | `moonshotai/kimi-k2.5` | same model |
| Embeddings | `openai/text-embedding-3-small` | ~$0.02 / M |

Embedding the full 60-product catalogue (753 chunks) costs under one cent. A full
build-and-demo session typically costs well under a dollar — check `/api/costs`
or the frontend's Costs page for real numbers from your own run.

---

## Quick start

**1. Clone and configure**

```bash
git clone <your-repo-url>
cd ai-shopping-assistant
cp .env.example .env
```

Open `.env` and set `OPENROUTER_API_KEY` (get one at https://openrouter.ai/keys).

**2. Start the database**

```bash
docker compose up -d
```

Postgres with pgvector on `:5433` (not the default `:5432` — see *Known gotchas*
below), Adminer at http://localhost:8080. The schema in
`backend/migrations/001_init.sql` applies automatically on first start.

<details>
<summary>No Docker on your machine?</summary>

Install PostgreSQL 16 locally, then:

```bash
psql -U postgres -c "CREATE DATABASE ai_shopping;"
psql -U postgres -d ai_shopping -c "CREATE EXTENSION vector;"
psql -U postgres -d ai_shopping -f backend/migrations/001_init.sql
```

Update `DATABASE_URL` in `.env` to match your local credentials.
</details>

**3. Run the API**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

**4. Verify**

```bash
curl http://localhost:8000/health
```

Expect `"database": "ok"`, `"pgvector": "ok"` and `"openrouter_key": "set"`.

**Run the test suite** (needs the database from step 2 running, nothing else):

```bash
cd backend
pytest
```

29 tests, no network calls, no OpenRouter cost — each runs inside a transaction
that's rolled back afterwards, so it never touches the real seeded catalogue.
`search_knowledge` (the one tool that calls the embeddings API) is deliberately
untested here; that's what `eval/run_eval.py` is for.

**5. Load data and build the vector index**

```bash
python -m scripts.seed      # 60 products across 5 categories into SQL
python -m scripts.ingest    # chunk + embed + store vectors (idempotent — safe to re-run)
```

**6. Run the frontend**

```bash
cd frontend
cp .env.example .env.local   # point NEXT_PUBLIC_API_URL at your API if not :8000
npm install
npm run dev
```

Open http://localhost:3000 — every page from `frontend/FRONTEND_SPEC.md` is
live: `/` (keyword vs semantic, side by side), `/chat`, `/products`,
`/products/[id]`, `/compare`, `/visual-search` and `/costs`.

---

## Demo script (~10 minutes)

A walkthrough that hits every AI concept in the project, in order:

1. **Keyword vs. semantic, side by side.** Open `/` and search *"Docker"* —
   both columns agree, because the word is literally in the text. Now search
   the Bengali example chip (*"প্রোগ্রামিং করার জন্য ল্যাপটপ"*): keyword
   search returns nothing (no Bengali in the stored English text), semantic
   search finds the same laptops anyway. That gap is the whole pitch for RAG.
   Equivalent from the command line:
   ```bash
   curl "http://localhost:8000/api/products?category=Laptop&max_price=100000"
   curl -X POST http://localhost:8000/api/search/semantic \
     -H "Content-Type: application/json" \
     -d '{"query":"laptop good for programming and running docker"}'
   ```

2. **Bengali semantic search.** Same query, translated, on `/chat` in the
   frontend: *"প্রোগ্রামিং করার জন্য ভালো ল্যাপটপ কোনটা?"* — the multilingual
   embedding model finds the same laptops without any translation step.

3. **The router deciding for itself.** In `/chat`, ask three very different
   questions back to back and open the **"How this answer was built"** panel
   each time:
   - *"Show me laptops under 100000 taka"* → `search_products_sql`
   - *"Which laptop is good for programming?"* → `search_knowledge`
   - *"What does OLED mean?"* → no tool at all
   Nothing here is keyword-matched; `backend/app/services/tools.py` hands the
   LLM a menu and it picks.

4. **Memory across turns.** Follow up with *"Which one is lighter?"* — no
   product names repeated, yet it answers correctly from real spec numbers.

5. **Vision search.** Upload a product photo at `/visual-search`. Watch the
   structured JSON (category, brand guess, colours) appear before the SQL
   pre-filter narrows the catalogue and vector search ranks what's left.

6. **Buying guide mode.** `POST /api/chat` with `"mode": "buying_guide"` and an
   open-ended message like *"I need a laptop"* — it asks for budget and use
   case before recommending anything, instead of guessing.

7. **Review summary.**
   ```bash
   curl http://localhost:8000/api/products/1/review-summary
   ```
   `avg_rating` is a real average computed in Python; the prose summary is
   map-reduced over the reviews, not one giant prompt.

8. **The receipts.** `/costs` in the frontend (or `GET /api/costs`) — every
   call above is logged with real token counts.

9. **Prove retrieval quality, not just vibes.**
   ```bash
   cd backend && API_BASE=http://localhost:8000 python ../eval/run_eval.py
   ```
   Prints retrieval recall and routing accuracy against
   `eval/golden_questions.json`, split by English/Bengali.

---

## Known gotchas

- **Port 5432 conflicts on Windows.** A native PostgreSQL install commonly
  already owns `5432`, and Docker's port mapping silently loses to it — the API
  connects to the wrong database and fails auth. `docker-compose.yml` maps the
  container to host port **5433** by default to avoid this; `.env.example`
  matches. If your machine has no conflicting Postgres, either port works.
- **Windows terminal + Bengali/emoji output.** Some Windows consoles default to
  a non-UTF-8 codepage; `eval/run_eval.py` forces UTF-8 stdout so it doesn't
  crash mid-report. If you see mangled characters from `curl` in PowerShell,
  it's a terminal display issue, not corrupted data — check the raw response
  bytes or `Content-Type` header before assuming a bug.
- **`scripts/ingest.py` deletes stale chunks.** If you edit `data/products.json`
  and a chunk's text changes, re-running `ingest.py` removes the old embedded
  version before adding the new one — otherwise both versions stay searchable
  and confuse retrieval. This is deliberate, not data loss.

## Known limitations

- Retrieval recall on `eval/golden_questions.json` is currently **88%**
  (English 86%, Bengali 100%) for Phase 2's pure semantic-search cases, and
  **100%** on Phase 3's routing-accuracy cases. The one recurring recall miss
  (`"Which laptop is good for programming?"`) is explained in the eval output
  — embedding similarity matches literal wording, not answer polarity, so a
  hedged "avoid heavy IDEs" answer can outrank a confident "yes." This is why
  the chat router reads multiple retrieved chunks and reasons over them rather
  than trusting the single top vector hit.
- The `/api/search/keyword` endpoint behind the landing page's left column is
  a teaching prop (plain `ILIKE` over the same `document_chunks` text
  `/semantic` ranks) — it exists to make RULE 1's contrast visible, not as a
  real keyword search feature, and there's no equivalent UI for it elsewhere.
- The cost dashboard's dollar estimate prices **prompt tokens only** — OpenRouter's
  completion-token rate for `moonshotai/kimi-k2.5` isn't published in this
  README's pricing table, so real spend is higher than the figure shown.

---

## Building it with Claude Code

```bash
claude
```

Claude Code reads `CLAUDE.md` automatically. Start with:

> Read CLAUDE.md and docs/03-phase-plan.md. Walk me through where we are and
> what's next, one phase at a time.

Work one phase at a time. The phase plan has checkpoints for a reason.

---

## Repository map

```
CLAUDE.md            Rules and architecture constraints — read this first
docs/                Architecture, schema, AI pipeline, phase plan, decision log
backend/app/         FastAPI application
  services/tools.py  The router — the most important file in the project
  services/costs.py  Every OpenRouter call gets logged here
backend/migrations/  Numbered .sql files
backend/scripts/     seed.py, ingest.py
backend/tests/       pytest — retrieval, router dispatch, cost logging (no network calls)
eval/                Golden question set + retrieval/routing accuracy harness
data/                Sample catalogue (60 products, 5 categories)
frontend/            Next.js app — /chat, /visual-search, /costs
```

---

## Where to look first

If you only read three files: `CLAUDE.md`, `backend/app/services/tools.py`,
and `docs/02-ai-pipeline.md`.
