"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { cn } from "@/lib/cn";
import { Input, Textarea } from "@/components/ui/input";

type InlineEditFieldProps = {
  label: string;
  value: string;
  onSave: (value: string) => void;
  validate?: (value: string) => string | undefined;
  placeholder?: string;
  hint?: string;
  disabled?: boolean;
  multiline?: boolean;
  type?: React.HTMLInputTypeAttribute;
  autoComplete?: string;
  inputMode?: React.HTMLAttributes<HTMLInputElement>["inputMode"];
  className?: string;
  testId?: string;
};

/** Click-to-edit field — saves on blur or Enter; Escape cancels. */
export function InlineEditField({
  label,
  value,
  onSave,
  validate,
  placeholder = "Click to add…",
  hint,
  disabled,
  multiline = false,
  type = "text",
  autoComplete,
  inputMode,
  className,
  testId,
}: InlineEditFieldProps) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(value);
  const [error, setError] = useState<string>();
  const inputRef = useRef<HTMLInputElement | HTMLTextAreaElement>(null);

  useEffect(() => {
    if (!editing) setDraft(value);
  }, [value, editing]);

  useEffect(() => {
    if (editing) inputRef.current?.focus();
  }, [editing]);

  const commit = useCallback(() => {
    const trimmed = draft.trim();
    const err = validate?.(trimmed);
    if (err) {
      setError(err);
      return;
    }
    if (trimmed !== value.trim()) onSave(trimmed);
    setError(undefined);
    setEditing(false);
  }, [draft, onSave, validate, value]);

  const cancel = useCallback(() => {
    setDraft(value);
    setError(undefined);
    setEditing(false);
  }, [value]);

  const display = value.trim() || placeholder;
  const isEmpty = !value.trim();

  if (disabled) {
    return (
      <div className={cn("space-y-1", className)} data-testid={testId}>
        <p className="type-label text-text-secondary">{label}</p>
        <p className={cn("type-body", isEmpty && "text-text-muted italic")}>{display}</p>
        {hint && <p className="type-caption text-text-muted">{hint}</p>}
      </div>
    );
  }

  if (!editing) {
    return (
      <div className={cn("space-y-1", className)} data-testid={testId}>
        <p className="type-label text-text-secondary">{label}</p>
        <button
          type="button"
          onClick={() => setEditing(true)}
          className={cn(
            "interactive w-full rounded-card border border-transparent px-3 py-2.5 text-left",
            "min-h-[44px] hover:border-border-hairline hover:bg-navy-deep/40",
            "focus-visible:border-accent-royal/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan/30",
            isEmpty ? "text-text-muted italic" : "text-text-primary"
          )}
          aria-label={`Edit ${label}`}
        >
          {display}
        </button>
        {hint && <p className="type-caption text-text-muted">{hint}</p>}
      </div>
    );
  }

  const shared = {
    ref: inputRef as React.RefObject<HTMLInputElement & HTMLTextAreaElement>,
    id: `inline-${label.replace(/\s/g, "-").toLowerCase()}`,
    value: draft,
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
      setDraft(e.target.value),
    onBlur: commit,
    onKeyDown: (e: React.KeyboardEvent) => {
      if (e.key === "Enter" && !multiline) {
        e.preventDefault();
        commit();
      }
      if (e.key === "Escape") {
        e.preventDefault();
        cancel();
      }
    },
    placeholder,
    autoComplete,
    inputMode,
    "aria-invalid": !!error,
    className: cn(error && "border-status-red/50"),
  };

  return (
    <div className={cn("space-y-1", className)} data-testid={testId}>
      <label htmlFor={shared.id} className="type-label text-text-secondary">
        {label}
      </label>
      {multiline ? (
        <Textarea {...shared} rows={3} />
      ) : (
        <Input {...shared} type={type} />
      )}
      {error && (
        <p className="type-caption text-status-red" role="alert">
          {error}
        </p>
      )}
      {hint && !error && <p className="type-caption text-text-muted">{hint}</p>}
    </div>
  );
}
