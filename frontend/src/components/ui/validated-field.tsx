"use client";

import { useCallback } from "react";
import { FormField } from "@/components/ui/form-field";
import { Input, Select, Textarea } from "@/components/ui/input";
import { cn } from "@/lib/cn";

type BaseProps = {
  label: string;
  name: string;
  value: string;
  onChange: (value: string) => void;
  onBlur?: () => void;
  error?: string;
  hint?: string;
  required?: boolean;
  className?: string;
  placeholder?: string;
  disabled?: boolean;
  autoFocus?: boolean;
};

export function ValidatedTextField({
  label,
  name,
  value,
  onChange,
  onBlur,
  error,
  hint,
  required,
  className,
  placeholder,
  disabled,
  autoFocus,
  type = "text",
  autoComplete,
  inputMode,
  list,
}: BaseProps & {
  type?: React.HTMLInputTypeAttribute;
  autoComplete?: string;
  inputMode?: React.HTMLAttributes<HTMLInputElement>["inputMode"];
  list?: string;
}) {
  const handleBlur = useCallback(() => onBlur?.(), [onBlur]);

  return (
    <FormField
      label={label}
      name={name}
      error={error}
      hint={hint}
      required={required}
      className={className}
    >
      <Input
        id={name}
        name={name}
        type={type}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onBlur={handleBlur}
        placeholder={placeholder}
        disabled={disabled}
        autoComplete={autoComplete}
        inputMode={inputMode}
        list={list}
        aria-invalid={!!error}
        aria-describedby={
          error ? `${name}-error` : hint ? `${name}-hint` : undefined
        }
        required={required}
        autoFocus={autoFocus}
        className={cn(error && "border-status-red/50")}
      />
    </FormField>
  );
}

export function ValidatedTextAreaField({
  label,
  name,
  value,
  onChange,
  onBlur,
  error,
  hint,
  required,
  className,
  placeholder,
  disabled,
  rows = 3,
}: BaseProps & { rows?: number }) {
  return (
    <FormField
      label={label}
      name={name}
      error={error}
      hint={hint}
      required={required}
      className={className}
    >
      <Textarea
        id={name}
        name={name}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onBlur={() => onBlur?.()}
        placeholder={placeholder}
        disabled={disabled}
        rows={rows}
        aria-invalid={!!error}
        required={required}
      />
    </FormField>
  );
}

export function ValidatedSelectField({
  label,
  name,
  value,
  onChange,
  error,
  hint,
  required,
  className,
  disabled,
  children,
}: BaseProps & { children: React.ReactNode }) {
  return (
    <FormField
      label={label}
      name={name}
      error={error}
      hint={hint}
      required={required}
      className={className}
    >
      <Select
        id={name}
        name={name}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        disabled={disabled}
        aria-invalid={!!error}
        required={required}
      >
        {children}
      </Select>
    </FormField>
  );
}
