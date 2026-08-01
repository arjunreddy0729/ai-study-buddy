"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { Logo } from "@/components/Shell";
import { useAuth } from "@/lib/auth";

const FEATURES = [
  {
    title: "Answers you can check",
    body: "Every reply cites the exact passages it came from, with page numbers. If your notes do not cover something, it says so instead of inventing an answer.",
  },
  {
    title: "Built for whole textbooks",
    body: "Your material is split, embedded, and searched. A three-hundred-page PDF works the same as a one-page handout — nothing gets truncated away.",
  },
  {
    title: "Flashcards that schedule themselves",
    body: "Rate a card and it disappears until you need it again. Hard returns tomorrow, easy backs off for a week, and the gap widens as recall improves.",
  },
  {
    title: "Quizzes drawn from your syllabus",
    body: "Multiple-choice questions generated from the passages you uploaded, each with an explanation traced back to the source.",
  },
];

const STEPS = [
  { n: "1", title: "Upload", body: "Drop in a PDF or paste your notes." },
  { n: "2", title: "Indexed", body: "Split into passages and embedded for search." },
  { n: "3", title: "Study", body: "Ask, revise, test, and follow a plan." },
];

export default function LandingPage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && user) router.replace("/library");
  }, [loading, user, router]);

  return (
    <div className="flex min-h-screen flex-col">
      <header className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between px-5">
        <Logo />
        <div className="flex items-center gap-2">
          <Link href="/login" className="btn btn-ghost">
            Sign in
          </Link>
          <Link href="/signup" className="btn btn-primary">
            Get started
          </Link>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-5">
        <section className="py-20 text-center sm:py-28">
          <p className="mb-5 inline-flex items-center gap-2 rounded-full border border-border-subtle bg-surface px-3.5 py-1.5 text-xs font-medium text-ink-muted">
            <span className="h-1.5 w-1.5 rounded-full bg-teal" />
            Retrieval-augmented, grounded in your own notes
          </p>
          <h1 className="mx-auto max-w-3xl text-balance text-4xl font-semibold leading-[1.1] tracking-tight sm:text-6xl">
            Study from your material,{" "}
            <span className="bg-gradient-to-r from-accent-soft via-accent to-teal bg-clip-text text-transparent">
              not the internet&apos;s
            </span>
          </h1>
          <p className="mx-auto mt-6 max-w-xl text-pretty text-[17px] leading-relaxed text-ink-muted">
            Upload your lecture notes and get answers with citations, flashcards that
            schedule themselves, and a revision plan built from what you actually have to
            learn.
          </p>
          <div className="mt-9 flex flex-wrap items-center justify-center gap-3">
            <Link href="/signup" className="btn btn-primary !px-6 !py-3 !text-[15px]">
              Create a free account
            </Link>
            <Link href="/login" className="btn btn-ghost !px-6 !py-3 !text-[15px]">
              I already have one
            </Link>
          </div>
          <p className="mt-4 text-xs text-ink-faint">
            No API key needed — usage is capped per account.
          </p>
        </section>

        <section className="grid gap-3 pb-20 sm:grid-cols-2">
          {FEATURES.map((feature) => (
            <div key={feature.title} className="card-surface p-6">
              <h2 className="mb-2 text-[15px] font-semibold">{feature.title}</h2>
              <p className="text-sm leading-relaxed text-ink-muted">{feature.body}</p>
            </div>
          ))}
        </section>

        <section className="pb-24">
          <div className="grid gap-3 sm:grid-cols-3">
            {STEPS.map((step) => (
              <div key={step.n} className="flex items-start gap-3.5">
                <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full border border-border-subtle text-sm font-semibold text-accent-soft">
                  {step.n}
                </span>
                <div>
                  <p className="text-sm font-semibold">{step.title}</p>
                  <p className="mt-1 text-sm text-ink-muted">{step.body}</p>
                </div>
              </div>
            ))}
          </div>
        </section>
      </main>

      <footer className="border-t border-border-subtle py-6">
        <p className="mx-auto max-w-6xl px-5 text-xs text-ink-faint">
          Built by Kadari Arjun Reddy
        </p>
      </footer>
    </div>
  );
}
