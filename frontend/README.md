# Frontend

Next.js (App Router) + Tailwind, calling the FastAPI backend directly — no server
actions or API routes of its own. See [`FRONTEND_SPEC.md`](./FRONTEND_SPEC.md) for
the full page-by-page plan; this file is just the quick start.

## Built so far (Phase 3)

- `/chat` — conversational assistant, session persisted in `localStorage`,
  every AI answer has a collapsible **"How this answer was built"** panel
  showing which tools ran and which chunks/products backed the answer.
- `/` redirects to `/chat`.

The rest of `FRONTEND_SPEC.md` (`/products`, `/compare`, `/visual-search`, the
keyword-vs-semantic landing page) comes in later phases.

## Running

```bash
cp .env.example .env.local   # set NEXT_PUBLIC_API_URL if the API isn't on :8000
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). The backend must be running
first (`uvicorn app.main:app --reload` from `backend/`).
