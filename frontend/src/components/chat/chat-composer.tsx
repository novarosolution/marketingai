"use client";

import { useCallback, useEffect, useRef, type ReactNode } from "react";
import { Btn } from "@/components/ui/btn";
import { cn } from "@/lib/cn";
import { ChatAttachmentList } from "@/components/chat/chat-attachment-list";
import type { ChatAttachmentState } from "@/hooks/use-chat-attachments";
import { pickFromGallery, pickImageFromDevice } from "@/lib/camera-upload";

const ACCEPT =
  "image/*,audio/*,.pdf,.doc,.docx,.txt,.md,.csv,.xlsx,.xls,application/pdf,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";

type Props = {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  onStop?: () => void;
  streaming?: boolean;
  placeholder?: string;
  disabled?: boolean;
  attachments?: ChatAttachmentState[];
  onAddFiles?: (files: File[]) => void;
  onRemoveAttachment?: (localId: string) => void;
  onPasteFiles?: (files: File[]) => void;
  onVoiceToggle?: () => void;
  recording?: boolean;
  showAttach?: boolean;
  showCamera?: boolean;
  showMic?: boolean;
  maxLength?: number;
  footer?: ReactNode;
  inputTestId?: string;
  sendTestId?: string;
  className?: string;
};

export function ChatComposer({
  value,
  onChange,
  onSubmit,
  onStop,
  streaming = false,
  placeholder = "Message…",
  disabled = false,
  attachments = [],
  onAddFiles,
  onRemoveAttachment,
  onVoiceToggle,
  recording = false,
  showAttach = true,
  showCamera = true,
  showMic = true,
  maxLength = 12000,
  footer,
  inputTestId = "chat-input",
  sendTestId = "chat-send",
  className,
}: Props) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const uploading = attachments.some((a) => a.status === "uploading");
  const hasReadyAttachment = attachments.some((a) => a.status === "ready");
  const canSend =
    !streaming &&
    !disabled &&
    !uploading &&
    (value.trim().length > 0 || hasReadyAttachment);

  const resize = useCallback(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }, []);

  useEffect(() => {
    resize();
  }, [value, resize]);

  const handleFiles = (files: FileList | File[]) => {
    const list = Array.from(files);
    if (list.length && onAddFiles) onAddFiles(list);
  };

  const handlePaste = (e: React.ClipboardEvent) => {
    const files = Array.from(e.clipboardData.files);
    if (files.length && onAddFiles) {
      e.preventDefault();
      onAddFiles(files);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    if (onAddFiles && e.dataTransfer.files.length) {
      onAddFiles(Array.from(e.dataTransfer.files));
    }
  };

  return (
    <form
      className={cn(
        "sticky bottom-0 border-t border-divider bg-navy-base/95 p-4 pb-[calc(1rem+env(safe-area-inset-bottom))] backdrop-blur-xl",
        className
      )}
      onSubmit={(e) => {
        e.preventDefault();
        if (canSend) onSubmit();
      }}
      onDragOver={(e) => e.preventDefault()}
      onDrop={handleDrop}
    >
      {attachments.length > 0 && onRemoveAttachment && (
        <ChatAttachmentList items={attachments} onRemove={onRemoveAttachment} className="mb-3" />
      )}

      <div className="flex items-end gap-2">
        {showAttach && onAddFiles && (
          <>
            <input
              ref={fileRef}
              type="file"
              className="hidden"
              accept={ACCEPT}
              multiple
              onChange={(e) => {
                if (e.target.files?.length) handleFiles(e.target.files);
                e.target.value = "";
              }}
            />
            <Btn
              type="button"
              variant="ghost"
              size="lg"
              iconOnly
              disabled={disabled || uploading}
              loading={uploading}
              onClick={() => pickFromGallery((f) => onAddFiles([f]))}
              title="Attach file"
              aria-label="Attach file"
              data-testid="chat-attach"
            >
              📎
            </Btn>
            {showCamera && (
              <Btn
                type="button"
                variant="ghost"
                size="lg"
                iconOnly
                className="md:hidden"
                disabled={disabled || uploading}
                onClick={() => pickImageFromDevice((f) => onAddFiles([f]))}
                title="Camera"
                aria-label="Take photo"
                data-testid="chat-camera"
              >
                📷
              </Btn>
            )}
          </>
        )}

        {showMic && onVoiceToggle && (
          <Btn
            type="button"
            variant={recording ? "secondary" : "ghost"}
            size="lg"
            iconOnly
            disabled={disabled || streaming}
            onClick={onVoiceToggle}
            title={recording ? "Stop recording" : "Voice input"}
            aria-label={recording ? "Stop recording" : "Voice input"}
            aria-pressed={recording}
            data-testid="chat-mic"
          >
            🎤
          </Btn>
        )}

        <textarea
          ref={textareaRef}
          value={value}
          onChange={(e) => onChange(e.target.value.slice(0, maxLength))}
          onPaste={handlePaste}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              if (canSend) onSubmit();
            }
          }}
          placeholder={placeholder}
          disabled={disabled || streaming}
          rows={1}
          data-testid={inputTestId}
          aria-label="Message"
          className={cn(
            "min-h-[44px] max-h-[200px] flex-1 resize-none rounded-card-lg border border-border-hairline",
            "bg-navy-deep/55 px-3.5 py-2.5 text-base text-text-primary placeholder:text-text-muted",
            "transition-[border-color,box-shadow] duration-fast",
            "focus:border-accent-royal/35 focus:outline-none focus-visible:ring-2 focus-visible:ring-accent-cyan/80",
            "disabled:cursor-not-allowed disabled:opacity-50 sm:text-sm"
          )}
        />

        {streaming && onStop ? (
          <Btn type="button" variant="ghost" size="lg" onClick={onStop} data-testid="chat-stop">
            Stop
          </Btn>
        ) : (
          <Btn
            type="submit"
            size="lg"
            disabled={!canSend}
            data-testid={sendTestId}
            aria-label="Send message"
          >
            Send
          </Btn>
        )}
      </div>

      <div className="mt-2 flex items-center justify-between gap-2 type-micro text-text-muted">
        <span>
          {value.length > 0 && `${value.length.toLocaleString()} chars`}
          {uploading && (value.length > 0 ? " · " : "") + "Uploading…"}
        </span>
        <span className="hidden sm:inline">Enter to send · Shift+Enter for newline</span>
      </div>

      {footer && <div className="mt-2">{footer}</div>}
    </form>
  );
}
