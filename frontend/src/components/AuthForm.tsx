"use client";

import Link from "next/link";
import { useState } from "react";

import { ErrorNote, Logo, Spinner } from "@/components/Shell";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

interface Props {
  mode: "login" | "signup";
}

export function AuthForm({ mode }: Props) {
  const { login, signup } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [inviteCode, setInviteCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const isSignup = mode === "signup";

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);

    if (isSignup && password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }

    setBusy(true);
    try {
      await (isSignup
        ? signup(email, password, inviteCode || undefined)
        : login(email, password));
    } catch (caught) {
      setError(
        caught instanceof ApiError ? caught.message : "Something went wrong. Try again.",
      );
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col items-center justify-center px-5 py-12">
      <div className="w-full max-w-sm">
        <div className="mb-8 flex justify-center">
          <Logo />
        </div>

        <div className="card-surface p-7">
          <h1 className="text-xl font-semibold tracking-tight">
            {isSignup ? "Create your account" : "Welcome back"}
          </h1>
          <p className="mt-1.5 text-sm text-ink-muted">
            {isSignup
              ? "Free to start. No API key required."
              : "Sign in to reach your library."}
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label htmlFor="email" className="mb-1.5 block text-sm font-medium">
                Email
              </label>
              <input
                id="email"
                type="email"
                required
                autoComplete="email"
                className="field"
                placeholder="you@university.edu"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
              />
            </div>

            <div>
              <label htmlFor="password" className="mb-1.5 block text-sm font-medium">
                Password
              </label>
              <input
                id="password"
                type="password"
                required
                minLength={isSignup ? 8 : undefined}
                autoComplete={isSignup ? "new-password" : "current-password"}
                className="field"
                placeholder={isSignup ? "At least 8 characters" : "Your password"}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </div>

            {isSignup && (
              <div>
                <label htmlFor="invite" className="mb-1.5 block text-sm font-medium">
                  Invite code{" "}
                  <span className="font-normal text-ink-muted">(if you were given one)</span>
                </label>
                <input
                  id="invite"
                  type="text"
                  autoComplete="off"
                  className="field"
                  placeholder="Leave blank if the demo is open"
                  value={inviteCode}
                  onChange={(event) => setInviteCode(event.target.value)}
                />
              </div>
            )}

            <ErrorNote message={error} />

            <button type="submit" disabled={busy} className="btn btn-primary w-full">
              {busy && <Spinner />}
              {isSignup ? "Create account" : "Sign in"}
            </button>
          </form>
        </div>

        <p className="mt-5 text-center text-sm text-ink-muted">
          {isSignup ? "Already have an account? " : "New here? "}
          <Link
            href={isSignup ? "/login" : "/signup"}
            className="font-medium text-accent-soft hover:underline"
          >
            {isSignup ? "Sign in" : "Create one"}
          </Link>
        </p>
      </div>
    </div>
  );
}
