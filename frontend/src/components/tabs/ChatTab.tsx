"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import useSWR from "swr";

import { Citations } from "@/components/Citations";
import { Markdown } from "@/components/Markdown";
import { ErrorNote, Spinner } from "@/components/Shell";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { ChatMessage } from "@/lib/types";

const SUGGESTIONS = [
  "Explain the main concepts in simple terms",
  "What should I focus on for an exam?",
  "Give me a real-world analogy for this",
];

export function ChatTab({ documentId }: { documentId: number }) {
  const { refreshQuota } = useAuth();
  const [question, setQuestion] = useState("");
  const [thinking, setThinking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  const { data, mutate } = useSWR(["chat", documentId], () => api.chatHistory(documentId));
  const messages: ChatMessage[] = useMemo(() => data ?? [], [data]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, thinking]);

  const ask = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      if (!trimmed || thinking) return;

      setError(null);
      setQuestion("");
      setThinking(true);

      const optimistic: ChatMessage = {
        id: Date.now(),
        role: "user",
        content: trimmed,
        citations: [],
        created_at: new Date().toISOString(),
      };
      await mutate([...messages, optimistic], { revalidate: false });

      try {
        await api.ask(documentId, trimmed);
        await mutate();
        await refreshQuota();
      } catch (caught) {
        await mutate(messages, { revalidate: false });
        setQuestion(trimmed);
        setError(caught instanceof ApiError ? caught.message : "Could not get an answer.");
      } finally {
        setThinking(false);
      }
    },
    [documentId, thinking, refreshQuota, messages, mutate],
  );

  async function clear() {
    if (!window.confirm("Clear this conversation?")) return;
    await api.clearChat(documentId);
    await mutate([], { revalidate: false });
  }

  return (
    <div className="flex flex-col gap-4">
      {messages.length === 0 && !thinking && (
        <div className="card-surface p-6">
          <p className="text-[15px] font-semibold">Ask anything about this material</p>
          <p className="mt-1.5 text-sm text-ink-muted">
            Answers are drawn only from the passages you uploaded, and every one shows its
            sources.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            {SUGGESTIONS.map((suggestion) => (
              <button
                key={suggestion}
                onClick={() => ask(suggestion)}
                className="btn btn-ghost !py-2 !text-[13px]"
              >
                {suggestion}
              </button>
            ))}
          </div>
        </div>
      )}

      {messages.map((message) =>
        message.role === "user" ? (
          <div key={message.id} className="flex justify-end">
            <div className="max-w-[85%] rounded-2xl rounded-br-md bg-accent px-4 py-2.5 text-[15px] text-white">
              {message.content}
            </div>
          </div>
        ) : (
          <div key={message.id} className="card-surface px-5 py-4">
            <Markdown content={message.content} />
            <Citations citations={message.citations} />
          </div>
        ),
      )}

      {thinking && (
        <div className="card-surface flex items-center gap-2.5 px-5 py-4 text-sm text-ink-muted">
          <Spinner className="text-accent-soft" />
          Searching your material…
        </div>
      )}

      <div ref={endRef} />

      <ErrorNote message={error} />

      <form
        onSubmit={(event) => {
          event.preventDefault();
          ask(question);
        }}
        className="sticky bottom-4 flex gap-2"
      >
        <input
          className="field flex-1 !bg-surface"
          placeholder="Ask a question about this material…"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          disabled={thinking}
        />
        <button
          type="submit"
          disabled={thinking || !question.trim()}
          className="btn btn-primary"
        >
          Ask
        </button>
      </form>

      {messages.length > 0 && (
        <button
          onClick={clear}
          className="self-start text-xs text-ink-faint transition-colors hover:text-rose"
        >
          Clear conversation
        </button>
      )}
    </div>
  );
}
