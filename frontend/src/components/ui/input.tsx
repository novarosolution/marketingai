import { cn } from "@/lib/cn";

/** Shared form control styles — use across Input, Select, Textarea, search fields. */
export const fieldClassName = cn(
  "w-full rounded-card border border-border-hairline bg-navy-deep/40 px-3 py-2 text-sm text-text-primary",
  "placeholder:text-text-muted",
  "transition-all duration-fast ease-out",
  "hover:border-accent-royal/30 hover:bg-navy-deep/50",
  "focus:border-accent-royal/50 focus:bg-navy-deep/60 focus:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan focus-visible:ring-offset-2 focus-visible:ring-offset-navy-deep",
  "disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:border-border-hairline disabled:hover:bg-navy-deep/40",
  "read-only:cursor-default read-only:opacity-80",
  "aria-[invalid=true]:border-status-red/50 aria-[invalid=true]:focus-visible:ring-status-red/40"
);

export function Input({
  className,
  ...props
}: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cn(fieldClassName, className)} {...props} />;
}

export function Select({
  className,
  children,
  ...props
}: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select className={cn(fieldClassName, "text-text-secondary", className)} {...props}>
      {children}
    </select>
  );
}

export function Textarea({
  className,
  ...props
}: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      className={cn(fieldClassName, "min-h-[80px] resize-y", className)}
      {...props}
    />
  );
}
