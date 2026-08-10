# Frontend — build in Phase 3

Not scaffolded yet, deliberately. Generate it fresh so you get current versions:

```bash
cd frontend
npx create-next-app@latest . --typescript --tailwind --app --no-src-dir
```

## Pages

| Route | Purpose |
|---|---|
| `/` | Search bar with a toggle: **Keyword** vs **Semantic**. The side-by-side contrast is the demo. |
| `/products` | Filterable grid backed by `GET /api/products` (pure SQL, no AI) |
| `/products/[id]` | Detail page with a "Ask about this product" box |
| `/chat` | Conversational assistant with persistent history |
| `/visual-search` | Image upload -> analysis JSON -> matched products |
| `/compare` | Select 2–4 products, render the deterministic spec table |

## The one non-negotiable UI requirement

Every AI answer must render a collapsible **"How this answer was built"** panel showing:

1. Which tools the router called, and with what arguments
2. Which chunks were retrieved, with their similarity scores
3. Which products those chunks belong to

The API already returns this in `tools_used` and `sources`. This panel is what turns a
chat box into a teaching artefact — without it, the project looks like every other
ChatGPT wrapper.

## Chat memory on the client

- Keep `session_id` in `localStorage`
- On mount, call `GET /api/chat/sessions/{id}/messages` to restore the thread
- Send `session_id` with every `POST /api/chat`

## Notes

- API base URL from `NEXT_PUBLIC_API_URL`, default `http://localhost:8000`
- Bengali text needs a font with proper Bangla coverage — Noto Sans Bengali via
  `next/font/google` works well
- Keep it plain. Time spent on animations is time not spent on the AI pipeline.
