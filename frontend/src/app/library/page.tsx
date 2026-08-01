"use client";

import Link from "next/link";
import { useCallback, useRef, useState } from "react";
import useSWR from "swr";

import { EmptyState, ErrorNote, Spinner, TopBar } from "@/components/Shell";
import { ApiError, api } from "@/lib/api";
import { useRequireAuth } from "@/lib/auth";
import type { Document } from "@/lib/types";

const STATUS_STYLES: Record<Document["status"], string> = {
  ready: "bg-teal/15 text-teal",
  processing: "bg-amber/15 text-amber",
  failed: "bg-rose/15 text-rose",
};

function DocumentCard({
  doc,
  onDelete,
}: {
  doc: Document;
  onDelete: (id: number) => void;
}) {
  const [deleting, setDeleting] = useState(false);

  async function handleDelete(event: React.MouseEvent) {
    event.preventDefault();
    event.stopPropagation();
    if (!window.confirm(`Delete "${doc.title}" and everything generated from it?`)) return;

    setDeleting(true);
    try {
      await api.deleteDocument(doc.id);
      onDelete(doc.id);
    } catch {
      setDeleting(false);
    }
  }

  const body = (
    <div className="card-surface group relative flex h-full flex-col p-5 transition-colors hover:border-accent/40">
      <div className="mb-3 flex items-start justify-between gap-3">
        <h3 className="line-clamp-2 text-[15px] font-semibold leading-snug">{doc.title}</h3>
        <span
          className={`shrink-0 rounded-md px-2 py-0.5 text-[11px] font-medium ${STATUS_STYLES[doc.status]}`}
        >
          {doc.status}
        </span>
      </div>

      {doc.status === "failed" ? (
        <p className="text-sm text-rose">{doc.error}</p>
      ) : (
        <p className="text-sm text-ink-muted">
          {doc.page_count} {doc.page_count === 1 ? "page" : "pages"} · {doc.chunk_count}{" "}
          passages indexed
        </p>
      )}

      <div className="mt-auto flex items-center justify-between pt-4">
        <span className="text-xs text-ink-faint">
          {new Date(doc.created_at).toLocaleDateString()}
        </span>
        <button
          onClick={handleDelete}
          disabled={deleting}
          className="text-xs text-ink-faint opacity-0 transition-opacity hover:text-rose group-hover:opacity-100 disabled:opacity-50"
        >
          {deleting ? "Deleting…" : "Delete"}
        </button>
      </div>
    </div>
  );

  if (doc.status !== "ready") return body;
  return <Link href={`/documents/${doc.id}`}>{body}</Link>;
}

export default function LibraryPage() {
  const { user, loading, refreshQuota } = useRequireAuth();
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const {
    data: documents,
    isLoading,
    mutate,
  } = useSWR(user ? "documents" : null, () => api.listDocuments());

  const upload = useCallback(
    async (file: File) => {
      setError(null);
      setUploading(true);
      try {
        const created = await api.uploadDocument(file);
        await mutate((current) => [created, ...(current ?? [])], { revalidate: false });
        await refreshQuota();
        if (created.status === "failed") setError(created.error);
      } catch (caught) {
        setError(caught instanceof ApiError ? caught.message : "Upload failed.");
      } finally {
        setUploading(false);
      }
    },
    [refreshQuota, mutate],
  );

  if (loading || !user) {
    return (
      <div className="grid min-h-screen place-items-center">
        <Spinner className="text-ink-muted" />
      </div>
    );
  }

  return (
    <>
      <TopBar />
      <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-10">
        <div className="mb-8">
          <h1 className="text-2xl font-semibold tracking-tight">Your library</h1>
          <p className="mt-1.5 text-sm text-ink-muted">
            Upload a PDF or text file. It gets split into passages and indexed so every
            answer can point back to the source.
          </p>
        </div>

        <div
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            const file = event.dataTransfer.files?.[0];
            if (file) upload(file);
          }}
          className={`mb-6 rounded-2xl border-2 border-dashed p-10 text-center transition-colors ${
            dragging ? "border-accent bg-accent/5" : "border-border-subtle"
          }`}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,.txt,.md"
            className="hidden"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) upload(file);
              event.target.value = "";
            }}
          />

          {uploading ? (
            <div className="flex flex-col items-center gap-2.5">
              <Spinner className="text-accent-soft" />
              <p className="text-sm text-ink-muted">
                Extracting text and building the index…
              </p>
            </div>
          ) : (
            <>
              <p className="text-[15px] font-medium">Drop a file here</p>
              <p className="mt-1 text-sm text-ink-muted">PDF, TXT, or MD · up to 25 MB</p>
              <button
                onClick={() => inputRef.current?.click()}
                className="btn btn-primary mt-4"
              >
                Choose a file
              </button>
            </>
          )}
        </div>

        <div className="mb-6">
          <ErrorNote message={error} />
        </div>

        {isLoading || !documents ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {[0, 1, 2].map((key) => (
              <div key={key} className="skeleton h-36 rounded-2xl" />
            ))}
          </div>
        ) : documents.length === 0 ? (
          <EmptyState
            title="Nothing uploaded yet"
            hint="Add your first set of lecture notes and the study tools will unlock."
          />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {documents.map((doc) => (
              <DocumentCard
                key={doc.id}
                doc={doc}
                onDelete={(id) =>
                  mutate((current) => (current ?? []).filter((item) => item.id !== id), {
                    revalidate: false,
                  })
                }
              />
            ))}
          </div>
        )}
      </main>
    </>
  );
}
