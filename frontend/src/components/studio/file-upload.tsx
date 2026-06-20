"use client";

import { useCallback, useRef, useState } from "react";
import { cn } from "@/lib/cn";

type Props = {
  onFile: (file: File) => void;
  accept?: string;
  disabled?: boolean;
  label?: string;
  className?: string;
};

export function FileUpload({
  onFile,
  accept = "image/*,video/*,audio/*,.pdf,.doc,.docx,.csv,.txt,.md",
  disabled,
  label = "Drop files or click to upload",
  className,
}: Props) {
  const ref = useRef<HTMLInputElement>(null);
  const [drag, setDrag] = useState(false);

  const pick = useCallback(
    (file: File | undefined) => {
      if (file && !disabled) onFile(file);
    },
    [disabled, onFile]
  );

  return (
    <div
      role="button"
      tabIndex={0}
      onKeyDown={(e) => e.key === "Enter" && ref.current?.click()}
      onClick={() => !disabled && ref.current?.click()}
      onDragOver={(e) => {
        e.preventDefault();
        setDrag(true);
      }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        pick(e.dataTransfer.files[0]);
      }}
      className={cn(
        "cursor-pointer rounded-card border-2 border-dashed px-4 py-8 text-center transition-colors",
        drag ? "border-accent-cyan bg-accent-cyan/5" : "border-border-hairline hover:border-accent-royal/40",
        disabled && "pointer-events-none opacity-50",
        className
      )}
      data-testid="file-upload"
    >
      <input
        ref={ref}
        type="file"
        className="hidden"
        accept={accept}
        disabled={disabled}
        onChange={(e) => pick(e.target.files?.[0])}
      />
      <p className="text-sm text-text-secondary">{label}</p>
      <p className="mt-1 text-[10px] text-text-muted">Images, PDF, docs, CSV, audio, video</p>
    </div>
  );
}
