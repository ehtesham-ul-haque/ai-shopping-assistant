"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { compareProducts, type CompareResult } from "@/lib/api";

export default function ComparePage() {
  return (
    <Suspense>
      <CompareContent />
    </Suspense>
  );
}

function CompareContent() {
  const searchParams = useSearchParams();
  const ids = (searchParams.get("ids") || "")
    .split(",")
    .map((s) => Number(s.trim()))
    .filter((n) => !Number.isNaN(n));

  const [result, setResult] = useState<CompareResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (ids.length < 2) return;
    setLoading(true);
    setError(null);
    compareProducts(ids)
      .then(setResult)
      .catch((e) => setError(e.message || "Could not compare these products."))
      .finally(() => setLoading(false));
    // ids is derived fresh from searchParams each render; comparing its
    // joined string keeps the effect from re-firing on every render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ids.join(",")]);

  return (
    <div className="max-w-4xl mx-auto w-full px-4 pt-2 pb-10 space-y-5">
      <header className="glass-amber rounded-3xl px-5 py-4">
        <h1 className="font-semibold text-lg text-amber-950 dark:text-white">Compare</h1>
        <p className="text-sm text-amber-950/70 dark:text-white/70">
          A deterministic spec table built straight from the database — the LLM
          never invents these numbers (CLAUDE.md RULE 2).
        </p>
      </header>

      {ids.length < 2 && (
        <div className="glass rounded-2xl p-5 text-sm text-neutral-600 dark:text-neutral-300">
          Pick 2–4 products to compare from{" "}
          <Link href="/products" className="underline font-medium">
            the products page
          </Link>
          .
        </div>
      )}

      {loading && <p className="text-sm text-neutral-400">Comparing…</p>}
      {error && <p className="text-sm text-red-500">{error}</p>}

      {result && !result.error && (
        <div className="glass rounded-2xl p-4 overflow-x-auto">
          <table className="w-full text-sm border-collapse">
            <thead>
              <tr className="text-left border-b border-white/30 dark:border-white/10">
                <th className="py-2 pr-4 text-neutral-500 dark:text-neutral-400">Spec</th>
                {result.products.map((p) => (
                  <th key={p.id} className="py-2 pr-4 font-semibold">
                    {p.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {result.table.map((row, i) => (
                <tr key={i} className="border-b border-white/20 dark:border-white/5 last:border-0">
                  <td className="py-2 pr-4 text-neutral-500 dark:text-neutral-400 whitespace-nowrap">
                    {String(row.spec).replace(/_/g, " ")}
                  </td>
                  {result.products.map((p) => (
                    <td key={p.id} className="py-2 pr-4">
                      {String(row[p.name] ?? "—")}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
