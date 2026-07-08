import { cn } from "@/lib/cn";

/** Shared form control styles — 16px on mobile prevents iOS zoom-on-focus. */
export const fieldClassName = cn(
  "w-full min-h-[44px] rounded-card border border-border-hairline bg-navy-deep/50 px-3 py-2.5",
  "text-base md:text-sm text-text-primary",
  "placeholder:text-text-muted",
  "transition-[border-color,background-color,box-shadow] duration-fast ease-out",
  "hover:border-accent-royal/25 hover:bg-navy-deep/60",
  "focus:border-accent-royal/40 focus:bg-navy-deep/70 focus:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan focus-visible:ring-offset-2",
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
    <select
      className={cn(
        fieldClassName,
        "cursor-pointer appearance-none bg-[length:12px] bg-[right_0.75rem_center] bg-no-repeat pr-9 text-text-secondary",
        "bg-[image:url('data:image/svg+xml;charset=utf-8,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 fill=%27none%27 viewBox=%270 0 24 24%27 stroke=%27%238494ad%27%3E%3Cpath stroke-linecap=%27round%27 stroke-linejoin=%27round%27 stroke-width=%272%27 d=%27M19.5 8.25l-7.5 7.5-7.5-7.5%27/%3E%3C/svg%3E')]",
        className
      )}
      {...props}
    >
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
      className={cn(fieldClassName, "min-h-[88px] resize-y py-2.5", className)}
      {...props}
    />
  );
}

export function SearchInput({
  className,
  ...props
}: React.InputHTMLAttributes<HTMLInputElement>) {
  return <Input type="search" className={cn("pl-9", className)} {...props} />;
}
