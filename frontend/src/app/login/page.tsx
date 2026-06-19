"use client";

import { FormEvent, useState } from "react";
import { useAuth } from "@/contexts/auth-context";

export default function LoginPage() {
  const { login, loading, user } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (!loading && user) {
    if (typeof window !== "undefined") window.location.href = "/";
    return null;
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(email, password);
    } catch {
      setError("Invalid email or password");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main id="main-content" className="flex min-h-screen items-center justify-center bg-navy-deep p-6">
      <div className="glass-card w-full max-w-md p-8">
        <h1 className="font-heading text-2xl font-bold text-gradient">
          Novaro AI
        </h1>
        <p className="mt-1 text-sm text-text-secondary">
          Sign in to your marketing command center
        </p>

        <form onSubmit={handleSubmit} className="mt-8 space-y-4" data-testid="login-form">
          <div>
            <label
              htmlFor="email"
              className="mb-1 block text-xs font-medium text-text-muted"
            >
              Email
            </label>
            <input
              id="email"
              data-testid="login-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm text-text-primary outline-none focus-visible:border-accent-royal focus-visible:ring-2 focus-visible:ring-accent-cyan"
              placeholder="you@novaro.in"
            />
          </div>
          <div>
            <label
              htmlFor="password"
              className="mb-1 block text-xs font-medium text-text-muted"
            >
              Password
            </label>
            <input
              id="password"
              data-testid="login-password"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2 text-sm text-text-primary outline-none focus-visible:border-accent-royal focus-visible:ring-2 focus-visible:ring-accent-cyan"
              placeholder="••••••••"
            />
          </div>

          {error && (
            <p className="text-sm text-status-red" role="alert">{error}</p>
          )}

          <button
            type="submit"
            data-testid="login-submit"
            disabled={submitting}
            className="w-full rounded-card bg-accent-gradient py-2.5 font-heading text-sm font-semibold text-navy-deep transition-opacity hover:opacity-90 disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan focus-visible:ring-offset-2 focus-visible:ring-offset-navy-deep"
          >
            {submitting ? "Signing in…" : "Sign in"}
          </button>
        </form>

        <p className="mt-6 text-center text-xs text-text-muted">
          Demo: priya@novaro.in / novaro123
        </p>
      </div>
    </main>
  );
}
