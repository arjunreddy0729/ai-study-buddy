"use client";

import { useState } from "react";
import useSWR from "swr";

import { EmptyState, ErrorNote, Spinner } from "@/components/Shell";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Card, DeckStats } from "@/lib/types";

const RATINGS = [
  { value: "hard", label: "Hard", hint: "Again tomorrow", tone: "text-rose border-rose/40" },
  { value: "medium", label: "Medium", hint: "In a few days", tone: "text-amber border-amber/40" },
  { value: "easy", label: "Easy", hint: "In a week", tone: "text-teal border-teal/40" },
];

export function CardsTab({ documentId }: { documentId: number }) {
  const { refreshQuota } = useAuth();
  const [index, setIndex] = useState(0);
  const [revealed, setRevealed] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [count, setCount] = useState(10);
  const [error, setError] = useState<string | null>(null);

  const { data, isLoading, mutate } = useSWR(["cards", documentId], async () => {
    const [cards, stats] = await Promise.all([
      api.listCards(documentId),
      api.deckStats(documentId),
    ]);
    return { cards, stats };
  });

  const cards: Card[] = data?.cards ?? [];
  const stats: DeckStats | undefined = data?.stats;

  async function generate() {
    setError(null);
    setGenerating(true);
    try {
      const created = await api.generateCards(documentId, count, "");
      await mutate({ cards: created, stats: await api.deckStats(documentId) });
      setIndex(0);
      setRevealed(false);
      await refreshQuota();
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Could not build a deck.");
    } finally {
      setGenerating(false);
    }
  }

  async function rate(rating: string) {
    const card = cards[index];
    if (!card) return;

    try {
      const updated = await api.rateCard(documentId, card.id, rating);
      await mutate({
        cards: cards.map((c) => (c.id === updated.id ? updated : c)),
        stats: await api.deckStats(documentId),
      });
    } catch {
      // A failed rating should not block the review session.
    }

    setRevealed(false);
    setIndex((current) => Math.min(current + 1, cards.length - 1));
  }

  async function reset() {
    await api.resetDeck(documentId);
    setIndex(0);
    setRevealed(false);
    await mutate();
  }

  if (isLoading) return <div className="skeleton h-64 rounded-2xl" />;

  if (cards.length === 0) {
    return (
      <div className="space-y-4">
        <ErrorNote message={error} />
        <EmptyState
          title="No flashcards yet"
          hint="Generate a deck from this material. Each card is written from a passage in your own notes."
          action={
            <div className="mt-2 flex items-center gap-2">
              <select
                className="field !w-auto"
                value={count}
                onChange={(event) => setCount(Number(event.target.value))}
              >
                {[6, 10, 15, 20].map((value) => (
                  <option key={value} value={value}>
                    {value} cards
                  </option>
                ))}
              </select>
              <button onClick={generate} disabled={generating} className="btn btn-primary">
                {generating && <Spinner />}
                Generate deck
              </button>
            </div>
          }
        />
      </div>
    );
  }

  const card = cards[index];

  return (
    <div className="space-y-4">
      <ErrorNote message={error} />

      {stats && (
        <div className="grid grid-cols-4 gap-2">
          {[
            { label: "Cards", value: stats.total, tone: "text-ink" },
            { label: "Due now", value: stats.due, tone: "text-accent-soft" },
            { label: "Reviewed", value: stats.reviewed, tone: "text-teal" },
            { label: "Hard", value: stats.hard, tone: "text-rose" },
          ].map((stat) => (
            <div key={stat.label} className="card-surface px-3 py-2.5 text-center">
              <p className={`text-lg font-semibold ${stat.tone}`}>{stat.value}</p>
              <p className="text-[11px] uppercase tracking-wider text-ink-faint">
                {stat.label}
              </p>
            </div>
          ))}
        </div>
      )}

      <div className="card-surface overflow-hidden">
        <div className="h-1 bg-surface-raised">
          <div
            className="h-full bg-gradient-to-r from-accent to-accent-soft transition-all"
            style={{ width: `${((index + 1) / cards.length) * 100}%` }}
          />
        </div>

        <div className="p-6">
          <div className="mb-4 flex items-center justify-between text-xs text-ink-faint">
            <span>
              Card {index + 1} of {cards.length}
            </span>
            <span className="flex items-center gap-2">
              {card.source_page > 0 && <span>Page {card.source_page}</span>}
              {card.due_date && <span>· next review {card.due_date}</span>}
            </span>
          </div>

          <button
            onClick={() => setRevealed((value) => !value)}
            className="w-full cursor-pointer text-left"
          >
            <p className="text-[11px] font-semibold uppercase tracking-wider text-accent-soft">
              Question
            </p>
            <p className="mt-2 text-lg leading-relaxed">{card.front}</p>

            <div
              className={`grid transition-all duration-200 ${
                revealed ? "mt-5 grid-rows-[1fr] opacity-100" : "grid-rows-[0fr] opacity-0"
              }`}
            >
              <div className="overflow-hidden">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-teal">
                  Answer
                </p>
                <p className="mt-2 leading-relaxed text-ink-muted">{card.back}</p>
              </div>
            </div>
          </button>

          {!revealed && (
            <button onClick={() => setRevealed(true)} className="btn btn-ghost mt-5 w-full">
              Show answer
            </button>
          )}

          {revealed && (
            <div className="mt-6">
              <p className="mb-2.5 text-sm font-medium">How well did you know it?</p>
              <div className="grid grid-cols-3 gap-2">
                {RATINGS.map((rating) => (
                  <button
                    key={rating.value}
                    onClick={() => rate(rating.value)}
                    className={`rounded-xl border bg-transparent px-3 py-3 transition-colors hover:bg-surface-raised ${rating.tone}`}
                  >
                    <span className="block text-sm font-semibold">{rating.label}</span>
                    <span className="mt-0.5 block text-[11px] text-ink-faint">
                      {rating.hint}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      <div className="flex items-center justify-between">
        <div className="flex gap-2">
          <button
            onClick={() => {
              setIndex((current) => Math.max(0, current - 1));
              setRevealed(false);
            }}
            disabled={index === 0}
            className="btn btn-ghost"
          >
            Previous
          </button>
          <button
            onClick={() => {
              setIndex((current) => Math.min(cards.length - 1, current + 1));
              setRevealed(false);
            }}
            disabled={index >= cards.length - 1}
            className="btn btn-ghost"
          >
            Next
          </button>
        </div>

        <div className="flex gap-2">
          <button onClick={reset} className="btn btn-ghost">
            Reset progress
          </button>
          <button onClick={generate} disabled={generating} className="btn btn-ghost">
            {generating && <Spinner />}
            Regenerate
          </button>
        </div>
      </div>
    </div>
  );
}
