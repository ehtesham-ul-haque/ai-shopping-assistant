# Architecture

## The one-sentence version

A user asks a question in Bengali or English (or uploads a photo); an LLM decides which
data source can answer it; structured facts come from PostgreSQL, meaning-based matches
come from pgvector; the LLM writes the final answer using only what those sources returned.

## Request flow

```
                       User (Next.js)
                             |
                    POST /api/chat  { message, session_id }
                             |
                             v
        +---------------------------------------------+
        |            FastAPI  chat router              |
        |  1. load memory (summary + last 8 turns)     |
        +---------------------------------------------+
                             |
                             v
        +---------------------------------------------+
        |   LLM (Kimi K2.5) with a menu of 4 tools     |  <-- THE ROUTER
        |   "which data source can answer this?"       |
        +---------------------------------------------+
             |            |             |            |
             v            v             v            v
   search_products_sql  search_knowledge  get_product  compare_products
             |            |             |            |
             v            v             v            v
        PostgreSQL     pgvector      PostgreSQL   PostgreSQL (deterministic)
             |            |             |            |
             +------------+------+------+------------+
                                 |
                       tool results fed back
                                 |
                                 v
                     LLM writes the final answer
                                 |
                                 v
             { answer, tools_used[], sources[] }  <-- traceable
```

## Why each piece exists

| Component | Teaching purpose |
|---|---|
| PostgreSQL tables | Structured data modelling, constraints, joins |
| pgvector | Vector storage, cosine distance, HNSW indexing |
| Embedding pipeline | Chunking, overlap, hashing to avoid re-paying |
| Tool definitions | How an LLM chooses a data source — the core lesson |
| RAG loop | Grounding an answer in retrieved evidence |
| Vision step | Turning pixels into structured, filterable attributes |
| Chat memory | Managing context windows without unbounded cost |
| Eval harness | Proving retrieval works instead of assuming it |

## Why pgvector and not Chroma/Pinecone

One database instead of two. The join between a vector hit and its product row is a
plain SQL `JOIN`, not an application-level lookup by id. For 500 products the
performance difference is irrelevant, and the simplicity is worth a great deal when
the goal is a system somebody can read and understand.

## Why no LangChain

LangChain would hide the chunking, the retrieval and the tool loop behind three lines
of configuration. Those three things are the entire point of the project. Everything
here is written out explicitly using `httpx` and SQL.
