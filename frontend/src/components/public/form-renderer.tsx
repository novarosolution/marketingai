"use client";

import { useState } from "react";
import { publicFetch } from "@/lib/public-api";
import { getSessionId } from "@/lib/session";
import type { FormField, LeadForm } from "@/lib/types";
import { cn } from "@/lib/cn";

interface FormRendererProps {
  form: LeadForm;
  headline?: string;
  className?: string;
  onSuccess?: (message: string) => void;
}

export function FormRenderer({
  form,
  headline,
  className,
  onSuccess,
}: FormRendererProps) {
  const [values, setValues] = useState<Record<string, string>>({});
  const [consent, setConsent] = useState(false);
  const [hp, setHp] = useState("");
  const [status, setStatus] = useState<"idle" | "loading" | "done" | "error">(
    "idle"
  );
  const [message, setMessage] = useState("");
  const settings = form.settings;

  const setField = (name: string, value: string) =>
    setValues((v) => ({ ...v, [name]: value }));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (settings.dpdpConsentRequired && !consent) {
      setStatus("error");
      setMessage("Please accept the consent checkbox (DPDP).");
      return;
    }
    setStatus("loading");
    try {
      const res = await publicFetch<{ message: string; contactId?: string }>(
        `/forms/${form._id}/submit`,
        {
          method: "POST",
          body: JSON.stringify({
            data: { ...values, [settings.honeypotField || "_hp"]: hp },
            consentGiven: consent,
            source: "landing_page",
            sessionId: getSessionId(),
          }),
        }
      );
      setStatus("done");
      setMessage(res.message);
      onSuccess?.(res.message);
      if (settings.redirectUrl) {
        window.location.href = settings.redirectUrl;
      }
    } catch (err) {
      setStatus("error");
      setMessage(err instanceof Error ? err.message : "Submission failed");
    }
  };

  const renderField = (field: FormField) => {
    if (field.type === "consent") return null;
    const common =
      "w-full rounded-card border border-border-hairline bg-white/5 px-3 py-2 text-sm text-text-primary placeholder:text-text-muted focus:border-accent-royal/50 focus:outline-none";

    if (field.type === "textarea") {
      return (
        <textarea
          key={field.id}
          required={field.required}
          placeholder={field.placeholder}
          rows={3}
          className={common}
          value={values[field.name] ?? ""}
          onChange={(e) => setField(field.name, e.target.value)}
        />
      );
    }
    if (field.type === "select") {
      return (
        <select
          key={field.id}
          required={field.required}
          className={common}
          value={values[field.name] ?? ""}
          onChange={(e) => setField(field.name, e.target.value)}
        >
          <option value="">Select…</option>
          {field.options.map((o) => (
            <option key={o} value={o}>
              {o}
            </option>
          ))}
        </select>
      );
    }
    return (
      <input
        key={field.id}
        type={field.type === "email" ? "email" : field.type === "phone" ? "tel" : "text"}
        required={field.required}
        placeholder={field.placeholder}
        className={common}
        value={values[field.name] ?? ""}
        onChange={(e) => setField(field.name, e.target.value)}
      />
    );
  };

  if (status === "done") {
    return (
      <div className={cn("rounded-card-lg border border-status-green/30 bg-status-green/10 p-6 text-center", className)}>
        <p className="text-status-green font-medium">{message}</p>
      </div>
    );
  }

  return (
    <form onSubmit={submit} className={cn("space-y-4", className)} data-testid="public-form">
      {headline && (
        <h3 className="font-heading text-lg font-semibold text-text-primary">{headline}</h3>
      )}
      <input
        type="text"
        name={settings.honeypotField || "_hp"}
        value={hp}
        onChange={(e) => setHp(e.target.value)}
        className="hidden"
        tabIndex={-1}
        autoComplete="off"
        aria-hidden
      />
      {form.fields
        .filter((f) => f.type !== "consent")
        .map((field) => (
          <div key={field.id}>
            <label className="mb-1 block text-xs font-medium text-text-secondary">
              {field.label}
              {field.required && <span className="text-status-red"> *</span>}
            </label>
            {renderField(field)}
          </div>
        ))}
      {settings.dpdpConsentRequired && (
        <label className="flex items-start gap-2 text-xs text-text-muted">
          <input
            type="checkbox"
            checked={consent}
            onChange={(e) => setConsent(e.target.checked)}
            className="mt-0.5"
            required
          />
          <span>{settings.consentText}</span>
        </label>
      )}
      {status === "error" && (
        <p className="text-xs text-status-red">{message}</p>
      )}
      <button
        type="submit"
        disabled={status === "loading"}
        className="w-full rounded-card bg-accent-gradient py-2.5 font-heading text-sm font-semibold text-navy-deep hover:opacity-90 disabled:opacity-50"
      >
        {status === "loading" ? "Submitting…" : "Submit"}
      </button>
    </form>
  );
}
