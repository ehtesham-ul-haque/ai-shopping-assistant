"use client";

import { useEffect, useRef, useState } from "react";
import {
  fetchSessionHistory,
  sendChatMessage,
  type Source,
  type ToolTrace,
} from "@/lib/api";
import TracePanel from "@/components/TracePanel";

const SESSION_KEY = "aisa_chat_session_id";

type DisplayMessage = {
  role: "user" | "assistant";
  content: string;
  tools_used?: ToolTrace[];
  sources?: Source[];
};

export default function ChatPage() {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<DisplayMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  // Restore the session from localStorage on mount and replay its history,
  // so a page refresh doesn't lose the conversation (frontend/README.md).
  useEffect(() => {
    const stored = localStorage.getItem(SESSION_KEY);
    if (!stored) {
      setLoadingHistory(false);
      return;
    }
    setSessionId(stored);
    fetchSessionHistory(stored)
      .then((rows) => {
        setMessages(
          rows
            .filter((r) => r.role === "user" || r.role === "assistant")
            .map((r) => ({
              role: r.role as "user" | "assistant",
              content: r.content,
              tools_used: r.tool_calls ?? [],
              sources: r.sources ?? [],
            }))
        );
      })
      .catch(() => setError("Could not restore previous conversation."))
      .finally(() => setLoadingHistory(false));
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  async function handleSend() {
    const text = input.trim();
    if (!text || sending) return;

    setInput("");
    setError(null);
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setSending(true);

    try {
      const res = await sendChatMessage(text, sessionId);
      if (res.session_id !== sessionId) {
        setSessionId(res.session_id);
        localStorage.setItem(SESSION_KEY, res.session_id);
      }
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.answer,
          tools_used: res.tools_used,
          sources: res.sources,
        },
      ]);
    } catch {
      setError("Something went wrong reaching the assistant. Please try again.");
    } finally {
      setSending(false);
    }
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  return (
    <div className="flex flex-col h-[calc(100dvh-4.5rem)] max-w-3xl mx-auto w-full px-4">
      <header className="glass-violet rounded-3xl px-5 py-4 mt-2 mb-4">
        <h1 className="font-semibold text-violet-950 dark:text-white">
          AI Shopping Assistant
        </h1>
        <p className="text-xs text-violet-950/70 dark:text-white/70">
          Ask in English or Bengali — প্রশ্ন বাংলাতেও করতে পারেন
        </p>
      </header>

      <div className="flex-1 overflow-y-auto space-y-4 pb-4">
        {loadingHistory && (
          <p className="text-sm text-neutral-400">Loading conversation…</p>
        )}

        {!loadingHistory && messages.length === 0 && (
          <div className="glass rounded-2xl px-4 py-3 text-sm text-neutral-500 dark:text-neutral-400">
            Try: &quot;Show me laptops under 100000 taka&quot; or &quot;প্রোগ্রামিং
            করার জন্য ভালো ল্যাপটপ কোনটা?&quot;
          </div>
        )}

        {messages.map((m, i) => (
          <div key={i} className={m.role === "user" ? "text-right" : "text-left"}>
            <div
              className={
                "inline-block max-w-[85%] rounded-2xl px-4 py-2.5 whitespace-pre-wrap text-sm text-left " +
                (m.role === "user"
                  ? "gradient-primary glossy text-white"
                  : "glass")
              }
            >
              {m.content}
            </div>
            {m.role === "assistant" && (
              <div className="max-w-[85%]">
                <TracePanel tools={m.tools_used ?? []} sources={m.sources ?? []} />
              </div>
            )}
          </div>
        ))}

        {sending && (
          <div className="text-left">
            <div className="inline-block rounded-2xl px-4 py-2.5 glass text-sm text-neutral-400">
              <span className="inline-flex gap-1">
                <span className="animate-bounce [animation-delay:-0.3s]">●</span>
                <span className="animate-bounce [animation-delay:-0.15s]">●</span>
                <span className="animate-bounce">●</span>
              </span>
            </div>
          </div>
        )}

        {error && <p className="text-sm text-red-500">{error}</p>}
        <div ref={bottomRef} />
      </div>

      <div className="glass rounded-3xl p-2.5 mb-4">
        <div className="flex gap-2 items-end">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask about a product…"
            rows={1}
            className="flex-1 resize-none rounded-2xl bg-white/50 dark:bg-white/5 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-violet-400"
          />
          <button
            onClick={handleSend}
            disabled={sending || !input.trim()}
            className="rounded-full gradient-primary glossy text-white px-6 py-2.5 text-sm font-medium disabled:cursor-not-allowed transition-transform active:scale-95"
          >
            Send
          </button>
        </div>
      </div>
    </div>
  );
}
