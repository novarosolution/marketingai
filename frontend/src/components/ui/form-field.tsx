import { cn } from "@/lib/cn";
import { Input, Select, Textarea } from "@/components/ui/input";

type FieldProps = {
  label: string;
  name: string;
  error?: string;
  hint?: string;
  required?: boolean;
  className?: string;
};

export function FormField({
  label,
  name,
  error,
  hint,
  required,
  className,
  children,
}: FieldProps & { children: React.ReactNode }) {
  const errorId = error ? `${name}-error` : undefined;
  const hintId = hint ? `${name}-hint` : undefined;

  return (
    <div className={cn("space-y-1.5", className)}>
      <label htmlFor={name} className="type-label block text-text-secondary">
        {label}
        {required && <span className="ml-0.5 text-status-red">*</span>}
      </label>
      {children}
      {hint && !error && (
        <p id={hintId} className="type-caption text-text-muted">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} className="type-caption text-status-red" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

export function TextField({
  label,
  name,
  error,
  hint,
  required,
  className,
  ...props
}: FieldProps & React.InputHTMLAttributes<HTMLInputElement>) {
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
        aria-invalid={!!error}
        aria-describedby={error ? `${name}-error` : hint ? `${name}-hint` : undefined}
        required={required}
        {...props}
      />
    </FormField>
  );
}

export function SelectField({
  label,
  name,
  error,
  hint,
  required,
  className,
  children,
  ...props
}: FieldProps &
  React.SelectHTMLAttributes<HTMLSelectElement> & {
    children: React.ReactNode;
  }) {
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
        aria-invalid={!!error}
        aria-describedby={error ? `${name}-error` : hint ? `${name}-hint` : undefined}
        required={required}
        {...props}
      >
        {children}
      </Select>
    </FormField>
  );
}

export function TextAreaField({
  label,
  name,
  error,
  hint,
  required,
  className,
  ...props
}: FieldProps & React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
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
        aria-invalid={!!error}
        aria-describedby={error ? `${name}-error` : hint ? `${name}-hint` : undefined}
        required={required}
        {...props}
      />
    </FormField>
  );
}
