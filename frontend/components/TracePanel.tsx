"use client";

import { useState } from "react";
import type { Source, ToolTrace } from "@/lib/api";

// CLAUDE.md's frontend spec calls this "the one non-negotiable UI requirement":
// every AI answer must show which tools ran and which chunks/products backed it,
// so the assistant reads as a traceable pipeline rather than a black-box chatbot.
export default function TracePanel({
  tools,
  sources,
}: {
  tools: ToolTrace[];
  sources: Source[];
}) {
  const [open, setOpen] = useState(false);

  if (tools.length === 0 && sources.length === 0) return null;

  return (
    <div className="mt-2 text-sm glass rounded-2xl overflow-hidden">
      <button
        onClick={() => setOpen((v) => !v)}
        className="w-full flex items-center justify-between px-4 py-2.5 text-neutral-600 dark:text-neutral-300 hover:bg-white/40 dark:hover:bg-white/10"
      >
        <span className="font-medium">✨ How this answer was built</span>
        <span>{open ? "▲" : "▼"}</span>
      </button>

      {open && (
        <div className="px-4 pb-4 space-y-3">
          {tools.length > 0 && (
            <div>
              <div className="font-medium text-neutral-500 dark:text-neutral-400 mb-1">
                Tools called
              </div>
              <ul className="space-y-1">
                {tools.map((t, i) => (
                  <li key={i} className="font-mono text-xs bg-white/50 dark:bg-white/5 rounded-lg p-2">
                    <span className="text-violet-600 dark:text-violet-400">{t.name}</span>
                    (
                    {JSON.stringify(t.arguments)}
                    )
                  </li>
                ))}
              </ul>
            </div>
          )}

          {sources.filter((s) => s.type === "chunk").length > 0 && (
            <div>
              <div className="font-medium text-neutral-500 dark:text-neutral-400 mb-1">
                Retrieved chunks
              </div>
              <ul className="space-y-1">
                {sources
                  .filter((s) => s.type === "chunk")
                  .map((s, i) => (
                    <li key={i} className="text-xs flex justify-between gap-2">
                      <span>
                        product #{s.product_id} · {s.source}
                      </span>
                      <span className="text-neutral-400">
                        {typeof s.score === "number" ? s.score.toFixed(3) : ""}
                      </span>
                    </li>
                  ))}
              </ul>
            </div>
          )}

          {sources.filter((s) => s.type === "product").length > 0 && (
            <div>
              <div className="font-medium text-neutral-500 dark:text-neutral-400 mb-1">
                Products referenced
              </div>
              <ul className="text-xs space-y-0.5">
                {sources
                  .filter((s) => s.type === "product")
                  .map((s, i) => (
                    <li key={i}>
                      #{s.id} {s.name}
                    </li>
                  ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
