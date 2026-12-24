"use client";

import { useState } from "react";

import type { Citation } from "@/lib/types";

export function Citations({ citations }: { citations: Citation[] }) {
  const [open, setOpen] = useState(false);
  if (!citations?.length) return null;

  return (
    <div className="mt-3 border-t border-border-subtle pt-3">
      <button
        onClick={() => setOpen((value) => !value)}
        className="flex items-center gap-1.5 text-xs font-medium text-ink-faint transition-colors hover:text-ink-muted"
        aria-expanded={open}
      >
        <span
          className={`transition-transform ${open ? "rotate-90" : ""}`}
          aria-hidden="true"
        >
          ›
        </span>
        {citations.length} {citations.length === 1 ? "source" : "sources"} from your
        material
      </button>

      {open && (
        <ol className="mt-2.5 space-y-2">
          {citations.map((citation, index) => (
            <li
              key={`${citation.chunk_id}-${index}`}
              className="rounded-lg border border-border-subtle bg-canvas px-3 py-2.5"
            >
              <div className="mb-1 flex items-center gap-2">
                <span className="rounded bg-accent/20 px-1.5 py-0.5 text-[10px] font-semibold text-accent-soft">
                  {citation.number ?? index + 1}
                </span>
                <span className="text-[11px] font-medium uppercase tracking-wider text-ink-faint">
                  Page {citation.page}
                </span>
              </div>
              <p className="text-xs leading-relaxed text-ink-muted">
                {citation.excerpt}
                {citation.excerpt.length >= 400 && "…"}
              </p>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
