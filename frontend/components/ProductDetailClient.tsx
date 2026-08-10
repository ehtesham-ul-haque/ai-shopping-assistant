"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  fetchProduct,
  fetchReviewSummary,
  sendChatMessage,
  type ProductDetail,
  type ReviewSummary,
  type Source,
  type ToolTrace,
} from "@/lib/api";
import TracePanel from "@/components/TracePanel";

export default function ProductDetailClient({ id }: { id: number }) {
  const [product, setProduct] = useState<ProductDetail | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchProduct(id)
      .then(setProduct)
      .catch((e) => {
        if (e.message === "not_found") setNotFound(true);
        else setError("Could not load this product.");
      });
  }, [id]);

  if (notFound) {
    return (
      <div className="max-w-3xl mx-auto w-full px-4 pt-8 text-center space-y-3">
        <p className="text-neutral-500 dark:text-neutral-400">
          No product with id {id}.
        </p>
        <Link href="/products" className="underline text-sm font-medium">
          Back to products
        </Link>
      </div>
    );
  }

  if (error) return <p className="text-sm text-red-500 px-4 pt-8">{error}</p>;
  if (!product) return <p className="text-sm text-neutral-400 px-4 pt-8">Loading…</p>;

  const discounted =
    product.discount_pct > 0
      ? Math.round(product.price * (1 - product.discount_pct / 100))
      : product.price;

  return (
    <div className="max-w-3xl mx-auto w-full px-4 pt-2 pb-16 space-y-5">
      <Link
        href="/products"
        className="inline-block text-sm text-neutral-500 dark:text-neutral-400 hover:underline"
      >
        ← All products
      </Link>

      <header className="glass-violet rounded-3xl px-5 py-5">
        <div className="text-xs text-violet-950/70 dark:text-white/70">
          {product.brand} · {product.category} · {product.sku}
        </div>
        <h1 className="font-semibold text-xl text-violet-950 dark:text-white">
          {product.name}
        </h1>
        <div className="flex items-baseline gap-3 mt-2">
          <span className="text-2xl font-semibold text-violet-950 dark:text-white">
            ৳{discounted.toLocaleString()}
          </span>
          {product.discount_pct > 0 && (
            <span className="text-sm line-through text-violet-950/50 dark:text-white/50">
              ৳{product.price.toLocaleString()}
            </span>
          )}
        </div>
        <div className="flex gap-4 mt-2 text-sm text-violet-950/80 dark:text-white/80">
          <span>{product.rating ? `★ ${product.rating}` : "No rating yet"}</span>
          <span>{product.review_count} reviews</span>
          <span>{product.stock > 0 ? `${product.stock} in stock` : "Out of stock"}</span>
        </div>
      </header>

      {Object.keys(product.specs).length > 0 && (
        <div className="glass rounded-2xl p-4">
          <h2 className="text-sm font-medium text-neutral-500 dark:text-neutral-400 mb-2">
            Specifications
          </h2>
          <table className="w-full text-sm">
            <tbody>
              {Object.entries(product.specs).map(([key, value]) => (
                <tr key={key} className="border-b border-white/20 dark:border-white/5 last:border-0">
                  <td className="py-1.5 pr-4 text-neutral-500 dark:text-neutral-400 capitalize">
                    {key.replace(/_/g, " ")}
                  </td>
                  <td className="py-1.5">{String(value)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <ReviewSummaryBox productId={product.id} />
      <AskAboutProduct productName={product.name} />
    </div>
  );
}

function ReviewSummaryBox({ productId }: { productId: number }) {
  const [summary, setSummary] = useState<ReviewSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSummarise() {
    setLoading(true);
    setError(null);
    try {
      setSummary(await fetchReviewSummary(productId));
    } catch {
      setError("Could not summarise reviews.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="glass-teal rounded-2xl p-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-sm font-medium text-teal-950 dark:text-white">
          Review summary
        </h2>
        {!summary && (
          <button
            onClick={handleSummarise}
            disabled={loading}
            className="glossy gradient-accent text-white text-xs font-medium rounded-full px-4 py-1.5 disabled:opacity-60"
          >
            {loading ? "Summarising…" : "Summarise reviews"}
          </button>
        )}
      </div>
      <p className="text-xs text-teal-950/60 dark:text-white/60 mt-1">
        Map-reduced over the reviews table, not one giant prompt — calls the AI
        only when you ask, since this costs a token or two (CLAUDE.md RULE 7).
      </p>
      {error && <p className="text-sm text-red-500 mt-2">{error}</p>}
      {summary && (
        <div className="mt-3 text-sm text-teal-950 dark:text-white/90 space-y-1">
          <div className="font-medium">
            {summary.avg_rating ? `★ ${summary.avg_rating} average` : "No ratings yet"} ·{" "}
            {summary.review_count} review{summary.review_count === 1 ? "" : "s"}
          </div>
          <p>{summary.summary}</p>
        </div>
      )}
    </div>
  );
}

function AskAboutProduct({ productName }: { productName: string }) {
  const [question, setQuestion] = useState("");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [answer, setAnswer] = useState<string | null>(null);
  const [tools, setTools] = useState<ToolTrace[]>([]);
  const [sources, setSources] = useState<Source[]>([]);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleAsk() {
    const q = question.trim();
    if (!q || sending) return;
    setSending(true);
    setError(null);
    try {
      // Anchoring the question to the product name (rather than a bare
      // product_id the LLM can't see) keeps this a normal chat turn that the
      // same router in tools.py handles — no separate code path needed.
      const res = await sendChatMessage(`About the ${productName}: ${q}`, sessionId);
      setSessionId(res.session_id);
      setAnswer(res.answer);
      setTools(res.tools_used);
      setSources(res.sources);
      setQuestion("");
    } catch {
      setError("Something went wrong asking that.");
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="glass-rose rounded-2xl p-4 space-y-3">
      <h2 className="text-sm font-medium text-rose-950 dark:text-white">
        Ask about this product
      </h2>
      <div className="flex gap-2">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleAsk()}
          placeholder="e.g. Is it good for travel?"
          className="flex-1 rounded-xl bg-white/60 dark:bg-white/10 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-rose-400"
        />
        <button
          onClick={handleAsk}
          disabled={sending || !question.trim()}
          className="glossy gradient-primary text-white rounded-xl px-4 py-2 text-sm font-medium"
        >
          Ask
        </button>
      </div>
      {error && <p className="text-sm text-red-500">{error}</p>}
      {sending && <p className="text-sm text-neutral-400">Thinking…</p>}
      {answer && (
        <div className="glass rounded-xl p-3 text-sm whitespace-pre-wrap">
          {answer}
          <TracePanel tools={tools} sources={sources} />
        </div>
      )}
    </div>
  );
}
