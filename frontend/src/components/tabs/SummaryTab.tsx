"use client";

import { useState } from "react";

import { Citations } from "@/components/Citations";
import { Markdown } from "@/components/Markdown";
import { EmptyState, ErrorNote, Spinner } from "@/components/Shell";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Summary } from "@/lib/types";

const DETAILS = ["Brief", "Balanced", "Detailed"];

export function SummaryTab({ documentId }: { documentId: number }) {
  const { refreshQuota } = useAuth();
  const [summary, setSummary] = useState<Summary | null>(null);
  const [detail, setDetail] = useState("Balanced");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function generate() {
    setError(null);
    setBusy(true);
    try {
      setSummary(await api.summarise(documentId, detail));
      await refreshQuota();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Could not summarise.");
    } finally {
      setBusy(false);
    }
  }

  const controls = (
    <div className="flex flex-wrap items-center gap-2">
      <div className="flex rounded-lg border border-border-subtle p-0.5">
        {DETAILS.map((value) => (
          <button
            key={value}
            onClick={() => setDetail(value)}
            className={`rounded-md px-3 py-1.5 text-sm transition-colors ${
              detail === value ? "bg-accent text-white" : "text-ink-muted hover:text-ink"
            }`}
          >
            {value}
          </button>
        ))}
      </div>
      <button onClick={generate} disabled={busy} className="btn btn-primary">
        {busy && <Spinner />}
        {summary ? "Regenerate" : "Summarise"}
      </button>
    </div>
  );

  if (!summary) {
    return (
      <div className="space-y-4">
        <ErrorNote message={error} />
        <EmptyState
          title="Condense this material"
          hint="A summary drawn from passages spread across the whole document, with citations back to the pages."
          action={<div className="mt-2">{controls}</div>}
        />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <ErrorNote message={error} />
      {controls}
      <div className="card-surface p-6">
        <Markdown content={summary.summary} />
        <Citations citations={summary.citations} />
      </div>
    </div>
  );
}
