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
  /** Use h2 when TopBar already renders the page h1 (dashboard layout). */
  headingLevel?: 1 | 2;
};

/** Action + toolbar row — no duplicate title (TopBar owns h1). */
export function PageActionsBar({
  action,
  toolbar,
  className,
}: {
  action?: React.ReactNode;
  toolbar?: React.ReactNode;
  className?: string;
}) {
  if (!action && !toolbar) return null;
  return (
    <div
      className={cn(
        "flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between",
        className
      )}
      data-testid="page-actions-bar"
    >
      {toolbar ? <div className="min-w-0 flex-1">{toolbar}</div> : <div className="flex-1" />}
      {action && <div className="flex shrink-0 flex-wrap items-center gap-2">{action}</div>}
    </div>
  );
}

/** Consistent page header — title, subtitle, primary action, optional breadcrumb. */
export function PageHeader({
  title,
  subtitle,
  action,
  breadcrumb,
  toolbar,
  className,
  headingLevel = 2,
}: PageHeaderProps) {
  const Heading = headingLevel === 1 ? "h1" : "h2";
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
          <Heading className="type-h1 truncate text-text-primary">{title}</Heading>
          {subtitle && (
            <p className="mt-1.5 type-body text-text-muted">{subtitle}</p>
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
