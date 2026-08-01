"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import useSWR from "swr";

import { ErrorNote, Spinner, TopBar } from "@/components/Shell";
import { CardsTab } from "@/components/tabs/CardsTab";
import { ChatTab } from "@/components/tabs/ChatTab";
import { PlanTab } from "@/components/tabs/PlanTab";
import { QuizTab } from "@/components/tabs/QuizTab";
import { SummaryTab } from "@/components/tabs/SummaryTab";
import { ApiError, api } from "@/lib/api";
import { useRequireAuth } from "@/lib/auth";
import type { Document } from "@/lib/types";

const TABS = [
  { key: "chat", label: "Ask" },
  { key: "cards", label: "Flashcards" },
  { key: "quiz", label: "Quiz" },
  { key: "summary", label: "Summary" },
  { key: "plan", label: "Plan" },
] as const;

type TabKey = (typeof TABS)[number]["key"];

export default function DocumentPage() {
  const { user, loading } = useRequireAuth();
  const params = useParams<{ id: string }>();
  const documentId = Number(params.id);

  const [tab, setTab] = useState<TabKey>("chat");

  const {
    data: doc,
    error: fetchError,
    isLoading,
  } = useSWR<Document>(
    user && !Number.isNaN(documentId) ? ["document", documentId] : null,
    () => api.getDocument(documentId),
  );

  const error = fetchError
    ? fetchError instanceof ApiError && fetchError.status === 404
      ? "That document does not exist, or is not yours."
      : "Could not load this document."
    : null;

  if (loading || !user || isLoading) {
    return (
      <div className="grid min-h-screen place-items-center">
        <Spinner className="text-ink-muted" />
      </div>
    );
  }

  if (error || !doc) {
    return (
      <>
        <TopBar />
        <main className="mx-auto w-full max-w-2xl px-5 py-16">
          <ErrorNote message={error ?? "Not found."} />
          <Link href="/library" className="btn btn-ghost mt-4">
            Back to library
          </Link>
        </main>
      </>
    );
  }

  return (
    <>
      <TopBar />
      <main className="mx-auto w-full max-w-4xl flex-1 px-5 py-8">
        <Link
          href="/library"
          className="text-sm text-ink-faint transition-colors hover:text-ink-muted"
        >
          ← Library
        </Link>

        <h1 className="mt-3 text-2xl font-semibold tracking-tight">{doc.title}</h1>
        <p className="mt-1 text-sm text-ink-muted">
          {doc.page_count} {doc.page_count === 1 ? "page" : "pages"} · {doc.chunk_count}{" "}
          passages indexed
        </p>

        <div className="sticky top-14 z-30 -mx-5 mb-6 mt-6 overflow-x-auto border-b border-border-subtle bg-canvas/85 px-5 backdrop-blur-md">
          <div className="flex gap-1">
            {TABS.map((item) => (
              <button
                key={item.key}
                onClick={() => setTab(item.key)}
                className={`relative whitespace-nowrap px-3.5 py-3 text-sm font-medium transition-colors ${
                  tab === item.key ? "text-ink" : "text-ink-faint hover:text-ink-muted"
                }`}
              >
                {item.label}
                {tab === item.key && (
                  <span className="absolute inset-x-2 -bottom-px h-0.5 rounded-full bg-accent" />
                )}
              </button>
            ))}
          </div>
        </div>

        {tab === "chat" && <ChatTab documentId={documentId} />}
        {tab === "cards" && <CardsTab documentId={documentId} />}
        {tab === "quiz" && <QuizTab documentId={documentId} />}
        {tab === "summary" && <SummaryTab documentId={documentId} />}
        {tab === "plan" && <PlanTab documentId={documentId} />}
      </main>
    </>
  );
}
