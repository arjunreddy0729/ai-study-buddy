"use client";

import Link from "next/link";

import { useAuth } from "@/lib/auth";

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <Link href="/" className="flex items-center gap-2.5 shrink-0">
      <span className="grid h-8 w-8 place-items-center rounded-lg bg-gradient-to-br from-accent to-accent-soft text-sm font-bold text-white">
        SB
      </span>
      {!compact && (
        <span className="text-[15px] font-semibold tracking-tight">Study Buddy</span>
      )}
    </Link>
  );
}

export function QuotaPill() {
  const { quota } = useAuth();
  if (!quota) return null;

  const pct = quota.limit ? Math.min(100, (quota.used / quota.limit) * 100) : 0;
  const low = quota.remaining < quota.limit * 0.15;

  return (
    <div
      className="hidden sm:flex items-center gap-2.5 rounded-lg border border-border-subtle px-3 py-1.5"
      title={`${quota.used.toLocaleString()} of ${quota.limit.toLocaleString()} tokens used today`}
    >
      <span className="text-[11px] font-medium uppercase tracking-wider text-ink-faint">
        Daily use
      </span>
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-surface-raised">
        <div
          className={`h-full rounded-full transition-all ${low ? "bg-rose" : "bg-accent"}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

export function TopBar() {
  const { user, logout } = useAuth();

  return (
    <header className="sticky top-0 z-40 border-b border-border-subtle bg-canvas/85 backdrop-blur-md">
      <div className="mx-auto flex h-14 max-w-6xl items-center justify-between gap-4 px-5">
        <div className="flex items-center gap-6">
          <Logo />
          {user && (
            <nav className="hidden sm:flex items-center gap-1">
              <Link
                href="/library"
                className="rounded-lg px-3 py-1.5 text-sm text-ink-muted transition-colors hover:bg-surface hover:text-ink"
              >
                Library
              </Link>
            </nav>
          )}
        </div>

        <div className="flex items-center gap-3">
          <QuotaPill />
          {user ? (
            <>
              <span className="hidden text-sm text-ink-faint md:inline">{user.email}</span>
              <button onClick={logout} className="btn btn-ghost !py-1.5 !px-3">
                Sign out
              </button>
            </>
          ) : (
            <Link href="/login" className="btn btn-ghost !py-1.5 !px-3">
              Sign in
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}

export function Spinner({ className = "" }: { className?: string }) {
  return (
    <svg
      className={`animate-spin ${className}`}
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" opacity="0.25" />
      <path
        d="M22 12a10 10 0 0 0-10-10"
        stroke="currentColor"
        strokeWidth="3"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function ErrorNote({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p
      role="alert"
      className="rounded-lg border border-rose/30 bg-rose/10 px-3.5 py-2.5 text-sm text-rose"
    >
      {message}
    </p>
  );
}

export function EmptyState({
  title,
  hint,
  action,
}: {
  title: string;
  hint: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="card-surface flex flex-col items-center gap-3 px-6 py-14 text-center">
      <p className="text-[15px] font-semibold">{title}</p>
      <p className="max-w-sm text-sm text-ink-muted">{hint}</p>
      {action}
    </div>
  );
}
