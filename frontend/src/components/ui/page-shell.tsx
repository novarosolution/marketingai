import Link from "next/link";
import { cn } from "@/lib/cn";

type BreadcrumbItem = {
  label: string;
  href?: string;
};

type PageHeaderProps = {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
  breadcrumb?: BreadcrumbItem[];
  toolbar?: React.ReactNode;
  className?: string;
};

/** Consistent page header — title, subtitle, primary action, optional breadcrumb. */
export function PageHeader({
  title,
  subtitle,
  action,
  breadcrumb,
  toolbar,
  className,
}: PageHeaderProps) {
  return (
    <header className={cn("space-y-3", className)} data-testid="page-header">
      {breadcrumb && breadcrumb.length > 0 && (
        <nav aria-label="Breadcrumb" className="type-micro text-text-muted">
          <ol className="flex flex-wrap items-center gap-1">
            {breadcrumb.map((item, i) => (
              <li key={`${item.label}-${i}`} className="flex items-center gap-1">
                {i > 0 && <span aria-hidden className="opacity-50">/</span>}
                {item.href ? (
                  <Link
                    href={item.href}
                    className="interactive-subtle rounded-xs px-0.5 hover:text-accent-cyan"
                  >
                    {item.label}
                  </Link>
                ) : (
                  <span className="text-text-secondary">{item.label}</span>
                )}
              </li>
            ))}
          </ol>
        </nav>
      )}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <h1 className="type-h1 truncate text-text-primary">{title}</h1>
          {subtitle && (
            <p className="mt-1 type-body truncate text-text-muted">{subtitle}</p>
          )}
        </div>
        {action && (
          <div className="flex shrink-0 flex-wrap items-center gap-2">{action}</div>
        )}
      </div>
      {toolbar}
    </header>
  );
}

type PageContentProps = {
  children: React.ReactNode;
  width?: "default" | "full" | "narrow";
  className?: string;
};

export function PageContent({
  children,
  width = "default",
  className,
}: PageContentProps) {
  return (
    <div
      className={cn(
        width === "full" && "page-content-full w-full",
        width === "default" && "page-content",
        width === "narrow" && "page-content max-w-3xl",
        className
      )}
    >
      {children}
    </div>
  );
}

type PageShellProps = {
  children: React.ReactNode;
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
  breadcrumb?: BreadcrumbItem[];
  toolbar?: React.ReactNode;
  width?: "default" | "full" | "narrow";
  className?: string;
};

/** Full page wrapper: optional header + constrained content area. */
export function PageShell({
  children,
  title,
  subtitle,
  action,
  breadcrumb,
  toolbar,
  width = "default",
  className,
}: PageShellProps) {
  return (
    <div className={cn("space-y-6", className)} data-testid="page-shell">
      {title && (
        <PageHeader
          title={title}
          subtitle={subtitle}
          action={action}
          breadcrumb={breadcrumb}
          toolbar={toolbar}
        />
      )}
      <PageContent width={width}>{children}</PageContent>
    </div>
  );
}
