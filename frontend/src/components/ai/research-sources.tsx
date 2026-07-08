"use client";

import { cn } from "@/lib/cn";
import type { AITrace } from "@/lib/types";

type WebSource = {
  title?: string;
  url?: string;
  date?: string;
  type?: string;
};

type Props = {
  trace?: AITrace | null;
  sources?: WebSource[];
  className?: string;
};

/** Clickable web research citations on AI answers. */
export function ResearchSources({ trace, sources, className }: Props) {
  const items: WebSource[] =
    sources ??
    (trace?.webSources as WebSource[] | undefined) ??
    (trace?.brainSources?.filter((s) => s.url) as WebSource[] | undefined) ??
    [];

  const withUrls = items.filter((s) => s.url);
  if (!withUrls.length) return null;

  return (
    <div
      className={cn(
        "rounded-card border border-accent-cyan/20 bg-accent-cyan/5 px-3 py-2",
        className
      )}
      data-testid="research-sources"
    >
      <p className="type-micro uppercase tracking-wide text-accent-cyan mb-1.5">
        Sources {trace?.webFromCache ? "· Brain cache" : trace?.webResearchUsed ? "· Web research" : ""}
      </p>
      <ul className="space-y-1">
        {withUrls.slice(0, 8).map((s, i) => (
          <li key={`${s.url}-${i}`} className="text-[11px] leading-snug">
            <a
              href={s.url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-accent-cyan hover:underline"
            >
              {s.title || s.url}
            </a>
            {s.date ? <span className="text-text-muted ml-1">· {s.date.slice(0, 10)}</span> : null}
          </li>
        ))}
      </ul>
    </div>
  );
}
