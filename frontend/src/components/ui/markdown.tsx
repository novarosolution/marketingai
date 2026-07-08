"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { cn } from "@/lib/cn";
import { CopyFeedback } from "@/components/ui/copy-feedback";

function CodeBlock({ children, className }: { children: string; className?: string }) {
  const lang = className?.replace("language-", "") ?? "";

  return (
    <div
      className="relative my-3 overflow-hidden rounded-card-lg border border-border-hairline bg-[#0a0f18]"
      data-testid="markdown-code-block"
    >
      <div className="flex items-center justify-between border-b border-border-hairline/80 bg-navy-deep/50 px-3 py-1.5">
        <span className="type-micro uppercase tracking-wide text-text-muted">{lang || "code"}</span>
        <CopyFeedback text={children} label="Copy code" />
      </div>
      <pre className="overflow-x-auto p-4 text-[13px] leading-relaxed">
        <code className="font-mono text-text-secondary">{children}</code>
      </pre>
    </div>
  );
}

export function Markdown({ content, className }: { content: string; className?: string }) {
  return (
    <div
      className={cn(
        "prose prose-invert prose-sm max-w-none",
        "prose-headings:font-heading prose-headings:text-text-primary prose-headings:tracking-tight",
        "prose-p:text-text-secondary prose-p:leading-relaxed",
        "prose-strong:text-text-primary prose-li:text-text-secondary prose-li:leading-relaxed",
        "prose-a:text-accent-cyan prose-a:no-underline hover:prose-a:underline",
        "prose-blockquote:border-accent-royal/30 prose-blockquote:text-text-muted",
        "prose-table:text-xs",
        className
      )}
      data-testid="markdown-content"
    >
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          code({ className, children, ...props }) {
            const text = String(children).replace(/\n$/, "");
            const inline = !className && !text.includes("\n");
            if (inline) {
              return (
                <code className="rounded px-1 py-0.5 bg-navy-deep/80 text-accent-cyan text-xs" {...props}>
                  {children}
                </code>
              );
            }
            return <CodeBlock className={className}>{text}</CodeBlock>;
          },
          table({ children }) {
            return (
              <div className="overflow-x-auto my-2" data-testid="markdown-table">
                <table className="min-w-full border border-border-hairline text-xs">{children}</table>
              </div>
            );
          },
          th({ children }) {
            return <th className="border border-border-hairline px-2 py-1 bg-navy-deep/60 text-left">{children}</th>;
          },
          td({ children }) {
            return <td className="border border-border-hairline px-2 py-1">{children}</td>;
          },
          ul({ children }) {
            return <ul className="list-disc pl-5 my-2 space-y-1">{children}</ul>;
          },
          ol({ children }) {
            return <ol className="my-3 list-decimal space-y-1.5 pl-5">{children}</ol>;
          },
          img({ src, alt }) {
            if (!src) return null;
            return (
              <figure className="my-4" data-testid="markdown-image">
                <a href={src} target="_blank" rel="noopener noreferrer" className="block">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={src}
                    alt={alt ?? "AI image"}
                    className="max-w-full rounded-card-lg border border-border-hairline shadow-1"
                    loading="lazy"
                  />
                </a>
                {alt ? (
                  <figcaption className="mt-1.5 type-caption text-text-muted">{alt}</figcaption>
                ) : null}
              </figure>
            );
          },
          a({ href, children }) {
            const isCitation = href?.startsWith("http");
            return (
              <a
                href={href}
                target={isCitation ? "_blank" : undefined}
                rel={isCitation ? "noopener noreferrer" : undefined}
                className="text-accent-cyan hover:underline"
              >
                {children}
              </a>
            );
          },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
