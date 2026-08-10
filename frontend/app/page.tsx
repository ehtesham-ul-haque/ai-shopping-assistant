"use client";

import { useState } from "react";
import Link from "next/link";
import { searchKeyword, searchSemantic, type SearchHit } from "@/lib/api";

const EXAMPLES = [
  "Docker",
  "programming",
  "প্রোগ্রামিং করার জন্য ল্যাপটপ",
];

export default function Home() {
  const [query, setQuery] = useState("");
  const [keywordHits, setKeywordHits] = useState<SearchHit[] | null>(null);
  const [semanticHits, setSemanticHits] = useState<SearchHit[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function runSearch(q: string) {
    const text = q.trim();
    if (!text) return;
    setQuery(text);
    setLoading(true);
    setError(null);
    try {
      const [kw, sem] = await Promise.all([
        searchKeyword(text),
        searchSemantic(text),
      ]);
      setKeywordHits(kw.results);
      setSemanticHits(sem.results);
    } catch {
      setError("Search failed. Is the API running?");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="max-w-5xl mx-auto w-full px-4 pt-2 pb-16 space-y-5">
      <header className="glass-violet rounded-3xl px-6 py-6 text-center">
        <h1 className="font-semibold text-xl text-violet-950 dark:text-white">
          Same catalogue. Same query. Two completely different search engines.
        </h1>
        <p className="text-sm text-violet-950/70 dark:text-white/70 mt-1">
          Keyword search does plain SQL text matching. Semantic search embeds
          your query and ranks by meaning. Run one query through both and
          watch them disagree — that gap is the entire point of RAG.
        </p>
      </header>

      <div className="glass rounded-2xl p-4 space-y-3">
        <div className="flex gap-2">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && runSearch(query)}
            placeholder="Try a product term, or ask in Bengali…"
            className="flex-1 rounded-xl bg-white/60 dark:bg-white/10 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-violet-400"
          />
          <button
            onClick={() => runSearch(query)}
            disabled={loading || !query.trim()}
            className="glossy gradient-primary text-white rounded-xl px-6 py-2.5 text-sm font-medium"
          >
            {loading ? "Searching…" : "Search"}
          </button>
        </div>
        <div className="flex flex-wrap gap-2">
          {EXAMPLES.map((ex) => (
            <button
              key={ex}
              onClick={() => runSearch(ex)}
              className="text-xs rounded-full px-3 py-1 bg-white/50 dark:bg-white/10 hover:bg-white/70 dark:hover:bg-white/20"
            >
              {ex}
            </button>
          ))}
        </div>
      </div>

      {error && <p className="text-sm text-red-500">{error}</p>}

      {keywordHits !== null && semanticHits !== null && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <ResultColumn
            title="Keyword search"
            subtitle="Plain SQL ILIKE — no AI"
            tint="glass-rose"
            hits={keywordHits}
            emptyHint={
              keywordHits.length === 0
                ? 'No literal match for "' + query + '" in the stored text.'
                : undefined
            }
          />
          <ResultColumn
            title="Semantic search"
            subtitle="Embeddings + cosine similarity"
            tint="glass-teal"
            hits={semanticHits}
          />
        </div>
      )}

      <div className="text-center pt-4">
        <Link href="/chat" className="text-sm underline text-neutral-500 dark:text-neutral-400">
          Or just talk to the assistant →
        </Link>
      </div>
    </div>
  );
}

function ResultColumn({
  title,
  subtitle,
  tint,
  hits,
  emptyHint,
}: {
  title: string;
  subtitle: string;
  tint: string;
  hits: SearchHit[];
  emptyHint?: string;
}) {
  return (
    <div className={`${tint} rounded-2xl p-4 space-y-3`}>
      <div>
        <h2 className="font-semibold">{title}</h2>
        <p className="text-xs text-neutral-700 dark:text-white/60">{subtitle}</p>
      </div>

      {hits.length === 0 && (
        <p className="text-sm text-neutral-600 dark:text-white/70">
          {emptyHint || "No results."}
        </p>
      )}

      <ul className="space-y-2">
        {hits.map((h) => (
          <li key={h.id} className="glass rounded-xl p-3 text-sm">
            <div className="flex justify-between gap-2">
              <span className="font-medium">{h.product_name}</span>
              {typeof h.score === "number" && (
                <span className="text-xs text-neutral-400 shrink-0">
                  {h.score.toFixed(3)}
                </span>
              )}
            </div>
            <p className="text-xs text-neutral-600 dark:text-white/60 mt-0.5">
              {h.content}
            </p>
          </li>
        ))}
      </ul>
    </div>
  );
}
