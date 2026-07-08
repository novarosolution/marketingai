"use client";

import { useState } from "react";
import { cn } from "@/lib/cn";
import { Btn } from "@/components/ui/btn";
import { formatFileSize, fileTypeLabel } from "@/lib/chat-upload";
import type { ChatAttachmentState } from "@/hooks/use-chat-attachments";

function FileIcon({ mime, name }: { mime: string; name: string }) {
  const label = fileTypeLabel(mime, name);
  return (
    <span
      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-card bg-navy-deep/70 text-[10px] font-medium text-accent-cyan"
      aria-hidden
    >
      {label.slice(0, 3)}
    </span>
  );
}

export function ChatAttachmentList({
  items,
  onRemove,
  className,
}: {
  items: ChatAttachmentState[];
  onRemove: (localId: string) => void;
  className?: string;
}) {
  const [preview, setPreview] = useState<string | null>(null);

  if (!items.length) return null;

  return (
    <>
      <ul
        className={cn("flex flex-wrap gap-2", className)}
        data-testid="chat-attachments"
        aria-label="Attached files"
      >
        {items.map((item) => {
          const isImage = item.file.type.startsWith("image/");
          const url = item.previewUrl || item.result?.url;

          return (
            <li
              key={item.localId}
              className={cn(
                "relative flex max-w-[220px] items-center gap-2 rounded-card border bg-navy-deep/40 p-1.5",
                item.status === "error"
                  ? "border-status-red/40"
                  : "border-border-hairline"
              )}
            >
              {isImage && url ? (
                <button
                  type="button"
                  className="h-12 w-12 shrink-0 overflow-hidden rounded-card ring-1 ring-border-hairline"
                  onClick={() => setPreview(url)}
                  aria-label={`Preview ${item.file.name}`}
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={url} alt="" className="h-full w-full object-cover" />
                </button>
              ) : (
                <FileIcon mime={item.file.type} name={item.file.name} />
              )}
              <div className="min-w-0 flex-1">
                <p className="truncate type-caption text-text-primary">{item.file.name}</p>
                <p className="type-micro text-text-muted">
                  {formatFileSize(item.file.size)}
                  {item.status === "uploading" && ` · ${item.progress}%`}
                  {item.status === "error" && " · Failed"}
                </p>
                {item.status === "uploading" && (
                  <div className="mt-1 h-0.5 overflow-hidden rounded-full bg-navy-base">
                    <div
                      className="h-full bg-accent-cyan transition-all"
                      style={{ width: `${item.progress}%` }}
                    />
                  </div>
                )}
                {item.status === "error" && item.error && (
                  <p className="mt-0.5 type-micro text-status-red line-clamp-2">{item.error}</p>
                )}
              </div>
              <Btn
                type="button"
                variant="ghost"
                size="sm"
                iconOnly
                aria-label={`Remove ${item.file.name}`}
                className="shrink-0 min-h-[28px] min-w-[28px]"
                onClick={() => onRemove(item.localId)}
              >
                ×
              </Btn>
            </li>
          );
        })}
      </ul>

      {preview && (
        <div
          className="fixed inset-0 z-modal flex items-center justify-center bg-[var(--modal-backdrop)] p-4"
          role="dialog"
          aria-modal
          onClick={() => setPreview(null)}
        >
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={preview}
            alt="Attachment preview"
            className="max-h-[85vh] max-w-full rounded-card-lg border border-border-hairline shadow-3"
            onClick={(e) => e.stopPropagation()}
          />
        </div>
      )}
    </>
  );
}
