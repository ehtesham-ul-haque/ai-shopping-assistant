# AI Pipeline

## A. Ingestion (offline, run once per data change)

```
products.json
     |
     v
seed.py  ---> SQL tables (products, reviews, categories, brands)
     |
     v
ingest.py
     |
     +--> split text into overlapping chunks (500 chars, 80 overlap)
     +--> SHA-256 each chunk
     +--> skip chunks whose hash already exists      <-- cost control
     +--> embed remaining chunks in batches of 96
     +--> store vectors in document_chunks
```

**Why overlap.** Without it, a sentence split across a boundary becomes unfindable.
This is the most common silent RAG bug.

## B. Text query (online)

```
question -> embed_query() -> 1536-dim vector
                 |
                 v
   SELECT ... ORDER BY embedding <=> query_vector LIMIT k
                 |
                 v
   top-k chunks + their product rows -> LLM -> answer
```

`<=>` is cosine distance. `1 - distance` gives a 0-1 similarity score, which is what
the API returns so the frontend can display confidence.

## C. Routing (the part that matters most)

The LLM receives four tools and picks. Examples of correct behaviour:

| Question | Correct tool | Why |
|---|---|---|
| "Laptops under 100000" | `search_products_sql` | A number is a fact, not a meaning |
| "Good laptop for programming" | `search_knowledge` | Suitability is a meaning |
| "Samsung phones in stock" | `search_products_sql` | Brand + availability are columns |
| "What do reviewers dislike?" | `search_knowledge` | Opinions live in review text |
| "S25 vs Redmi Note 14" | `compare_products` | Needs exact values, not recollection |
| "What is OLED?" | none | General knowledge; hitting the DB wastes money |

If routing accuracy is poor, fix the **tool descriptions** before blaming the model.
The description is the prompt.

## D. Vision

```
upload -> resize to 1024px -> base64 -> Kimi K2.5 vision
                                             |
                                             v
                         structured JSON, not a caption:
                         { category, product_type, colors[],
                           materials[], attributes[], search_phrase }
                                             |
                        +--------------------+--------------------+
                        v                                         v
              SQL filter on category                    embed(search_phrase)
                        |                                         |
                        +----------------> hybrid_search <--------+
                                                |
                                                v
                                        ranked product matches
```

**Why not just caption-then-embed.** A caption collapses a white shoe and a black shoe
into the same vector. Structured output lets us filter on category in SQL first (fast,
exact) and rank on the richer phrase second (fuzzy, semantic).

## E. Memory

Sent to the model each turn:

```
[system prompt]
[rolling summary of turns older than the window]   <- generated once past 20 messages
[last 8 user/assistant messages]
[the new question]
```

Cost stays flat no matter how long the conversation runs. Full history remains in
`chat_messages` and is retrievable via `GET /api/chat/sessions/{id}/messages`.
