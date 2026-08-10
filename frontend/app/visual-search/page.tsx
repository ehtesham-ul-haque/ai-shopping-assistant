"use client";

import { useState } from "react";
import { searchByImage, type VisionSearchResponse } from "@/lib/api";

export default function VisualSearchPage() {
  const [preview, setPreview] = useState<string | null>(null);
  const [result, setResult] = useState<VisionSearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleFile(file: File | undefined) {
    if (!file) return;
    setPreview(URL.createObjectURL(file));
    setResult(null);
    setError(null);
    setLoading(true);
    try {
      const res = await searchByImage(file);
      setResult(res);
    } catch {
      setError("Could not analyse that image. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  const isProduct = result && result.analysis.category !== "unknown";

  return (
    <div className="max-w-3xl mx-auto w-full px-4 pt-2 pb-10 space-y-6">
      <header className="glass-teal rounded-3xl px-5 py-4">
        <h1 className="font-semibold text-lg text-teal-950 dark:text-white">
          Visual search
        </h1>
        <p className="text-sm text-teal-950/70 dark:text-white/70">
          Upload a product photo. The vision model extracts structured attributes
          first, then we filter by category in SQL and rank by meaning — see{" "}
          <code>CLAUDE.md</code> RULE 4.
        </p>
      </header>

      <label className="glass block rounded-3xl p-10 text-center cursor-pointer hover:ring-2 hover:ring-teal-400 transition">
        <input
          type="file"
          accept="image/jpeg,image/png,image/webp"
          className="hidden"
          onChange={(e) => handleFile(e.target.files?.[0])}
        />
        {preview ? (
          // Local blob preview only, never rendered from an untrusted remote URL.
          // eslint-disable-next-line @next/next/no-img-element
          <img src={preview} alt="Upload preview" className="max-h-64 mx-auto rounded-2xl shadow-lg" />
        ) : (
          <span className="text-sm text-neutral-500 dark:text-neutral-400">
            📷 Click to upload a JPEG, PNG or WebP photo
          </span>
        )}
      </label>

      {loading && <p className="text-sm text-neutral-400">Analysing image…</p>}
      {error && <p className="text-sm text-red-500">{error}</p>}

      {result && (
        <div className="space-y-4">
          <div className="glass rounded-2xl p-4">
            <h2 className="text-sm font-medium text-neutral-500 dark:text-neutral-400 mb-2">
              Vision analysis (what the model saw)
            </h2>
            <pre className="text-xs bg-white/50 dark:bg-white/5 rounded-xl p-3 overflow-x-auto">
              {JSON.stringify(result.analysis, null, 2)}
            </pre>
          </div>

          {!isProduct && (
            <p className="text-sm text-neutral-500 dark:text-neutral-400">
              This doesn&apos;t look like a product we&apos;d have in the catalogue.
            </p>
          )}

          {isProduct && (
            <div>
              <h2 className="text-sm font-medium text-neutral-500 dark:text-neutral-400 mb-2">
                Matched products
              </h2>
              {result.matches.length === 0 ? (
                <p className="text-sm text-neutral-500 dark:text-neutral-400">
                  No close matches in the catalogue for this category.
                </p>
              ) : (
                <ul className="space-y-2">
                  {result.matches.map((m) => (
                    <li
                      key={m.id}
                      className="glass rounded-2xl p-3.5 text-sm flex justify-between gap-3"
                    >
                      <div>
                        <div className="font-medium">{m.product_name}</div>
                        <div className="text-neutral-500 dark:text-neutral-400 text-xs">
                          {m.content}
                        </div>
                      </div>
                      <div className="text-right shrink-0">
                        <div className="font-semibold">৳{m.price.toLocaleString()}</div>
                        <div className="text-xs text-neutral-400">
                          score {m.score.toFixed(3)}
                        </div>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
