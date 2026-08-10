"use client";

import { useEffect, useState } from "react";
import { fetchCostSummary, type CostSummary } from "@/lib/api";

export default function CostsPage() {
  const [data, setData] = useState<CostSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchCostSummary()
      .then(setData)
      .catch(() => setError("Could not load cost data."));
  }, []);

  return (
    <div className="max-w-3xl mx-auto w-full px-4 pt-2 pb-10 space-y-5">
      <header className="glass-amber rounded-3xl px-5 py-4">
        <h1 className="font-semibold text-lg text-amber-950 dark:text-white">
          Cost dashboard
        </h1>
        <p className="text-sm text-amber-950/70 dark:text-white/70">
          Every OpenRouter call this pipeline makes is logged to{" "}
          <code>ai_call_logs</code> (CLAUDE.md RULE 7).
        </p>
      </header>

      {error && <p className="text-sm text-red-500">{error}</p>}

      {data && (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
            <Stat label="Calls" value={data.totals.calls} tint="glass-violet" />
            <Stat label="Prompt tokens" value={data.totals.prompt_tokens} tint="glass-teal" />
            <Stat label="Completion tokens" value={data.totals.completion_tokens} tint="glass-rose" />
            <Stat
              label="Est. spend (prompt only)"
              value={`$${data.totals.estimated_usd_prompt_only.toFixed(4)}`}
              tint="glass-amber"
            />
          </div>

          <div className="glass rounded-2xl p-4 overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="text-left text-neutral-500 dark:text-neutral-400 border-b border-white/30 dark:border-white/10">
                  <th className="py-2 pr-3">Purpose</th>
                  <th className="py-2 pr-3">Model</th>
                  <th className="py-2 pr-3 text-right">Calls</th>
                  <th className="py-2 pr-3 text-right">Prompt tok</th>
                  <th className="py-2 pr-3 text-right">Completion tok</th>
                  <th className="py-2 pr-3 text-right">Avg latency</th>
                </tr>
              </thead>
              <tbody>
                {data.by_purpose.map((row, i) => (
                  <tr
                    key={i}
                    className="border-b border-white/20 dark:border-white/5 last:border-0"
                  >
                    <td className="py-2 pr-3 font-medium">{row.purpose}</td>
                    <td className="py-2 pr-3 text-neutral-500 dark:text-neutral-400">
                      {row.model}
                    </td>
                    <td className="py-2 pr-3 text-right">{row.calls}</td>
                    <td className="py-2 pr-3 text-right">{row.prompt_tokens}</td>
                    <td className="py-2 pr-3 text-right">{row.completion_tokens}</td>
                    <td className="py-2 pr-3 text-right">
                      {row.avg_latency_ms ? `${row.avg_latency_ms}ms` : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p className="text-xs text-neutral-400">{data.note}</p>
        </>
      )}
    </div>
  );
}

function Stat({
  label,
  value,
  tint,
}: {
  label: string;
  value: string | number;
  tint: string;
}) {
  return (
    <div className={`${tint} rounded-2xl p-3.5`}>
      <div className="text-neutral-700 dark:text-white/70 text-xs">{label}</div>
      <div className="font-semibold text-lg text-neutral-900 dark:text-white">{value}</div>
    </div>
  );
}
