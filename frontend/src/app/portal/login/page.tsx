"use client";

import { useState } from "react";
import { useAuth } from "@/contexts/auth-context";
import { Btn } from "@/components/ui/btn";

export default function PortalLoginPage() {
  const { loginPortal, loading } = useAuth();
  const [email, setEmail] = useState("portal@sahajclinic.in");
  const [password, setPassword] = useState("client123");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await loginPortal(email, password);
    } catch {
      setError("Invalid email or password");
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-navy-deep">
        <p className="text-text-muted">Loading…</p>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-navy-deep px-4">
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-sm rounded-card-lg border border-border-hairline bg-navy-base/80 p-8 space-y-4"
      >
        <div className="text-center mb-2">
          <p className="font-heading text-xl font-bold">Client Portal</p>
          <p className="text-xs text-text-muted mt-1">Sign in to view your dashboard</p>
        </div>
        <label className="block text-sm">
          <span className="text-text-muted text-xs">Email</span>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
            required
          />
        </label>
        <label className="block text-sm">
          <span className="text-text-muted text-xs">Password</span>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="mt-1 w-full rounded-card border border-border-hairline bg-navy-deep/60 px-3 py-2"
            required
          />
        </label>
        {error && <p className="text-xs text-status-red">{error}</p>}
        <Btn type="submit" className="w-full" disabled={submitting}>
          {submitting ? "Signing in…" : "Sign in"}
        </Btn>
        <p className="text-[10px] text-center text-text-muted">
          Demo: portal@sahajclinic.in / client123
        </p>
      </form>
    </div>
  );
}
