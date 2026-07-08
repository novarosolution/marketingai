"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useToast, getErrorMessage } from "@/contexts/toast-context";
import type { StudioImageGenerateResponse, StudioImageItem } from "@/lib/types";
import { Btn } from "@/components/ui/btn";
import {
  copyImageToClipboard,
  downloadImageAsset,
} from "./studio-export-utils";

type Props = {
  image: StudioImageItem;
  clientId: string;
  result: StudioImageGenerateResponse;
  onRegenerate: (opts?: { seed?: number; prompt?: string; variations?: number }) => void;
  onEditPrompt: (prompt: string) => void;
  onUpscaled?: (item: StudioImageItem) => void;
  generatePending: boolean;
};

export function GeneratedImageCard({
  image,
  clientId,
  result,
  onRegenerate,
  onEditPrompt,
  onUpscaled,
  generatePending,
}: Props) {
  const { toast } = useToast();
  const [downloadScale, setDownloadScale] = useState(1);

  const upscale = useMutation({
    mutationFn: async () => {
      const { data } = await api.post<StudioImageItem>(
        `/studio/upscale-image/${image.assetId}?clientId=${clientId}&scale=2`
      );
      return data;
    },
    onSuccess: (data) => {
      toast("HD upscaled copy saved to library", "success");
      onUpscaled?.(data);
    },
    onError: (e) => toast(getErrorMessage(e), "error"),
  });

  return (
    <div className="overflow-hidden rounded-card border border-border-hairline" data-testid="generated-image-card">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={image.url}
        alt={image.altText || result.altText || "AI generated"}
        className="w-full object-cover"
      />
      <div className="space-y-2 border-t border-border-hairline p-2">
        {image.caption && <p className="text-xs text-text-secondary line-clamp-2">{image.caption}</p>}
        {image.altText && <p className="text-[10px] text-text-muted">Alt: {image.altText}</p>}
        {image.seed != null && <p className="text-[10px] text-text-muted">Seed: {image.seed}</p>}
        <div className="flex flex-wrap gap-1">
          <Btn
            variant="ghost"
            size="sm"
            disabled={generatePending}
            onClick={() => onRegenerate({ seed: image.seed ?? undefined })}
          >
            Regenerate
          </Btn>
          <Btn
            variant="ghost"
            size="sm"
            disabled={generatePending}
            onClick={() =>
              onRegenerate({
                seed: image.seed != null ? image.seed + 1 : undefined,
                variations: 1,
              })
            }
          >
            Variation
          </Btn>
          <Btn variant="ghost" size="sm" onClick={() => onEditPrompt(result.imagePrompt)}>
            Edit prompt
          </Btn>
          <Btn variant="ghost" size="sm" disabled={upscale.isPending} onClick={() => upscale.mutate()}>
            {upscale.isPending ? "Upscaling…" : "Upscale HD"}
          </Btn>
        </div>
        <div className="flex flex-wrap items-center gap-1">
          <select
            value={downloadScale}
            onChange={(e) => setDownloadScale(+e.target.value)}
            className="rounded border border-border-hairline bg-navy-base/40 px-1 py-0.5 text-[10px]"
            aria-label="Download resolution"
          >
            <option value={1}>1×</option>
            <option value={1.5}>1.5× HD</option>
            <option value={2}>2× HD</option>
          </select>
          {(["png", "jpg", "webp"] as const).map((fmt) => (
            <Btn
              key={fmt}
              variant="ghost"
              size="sm"
              onClick={async () => {
                try {
                  await downloadImageAsset(image.assetId, fmt, downloadScale);
                  toast(`Downloaded ${fmt.toUpperCase()}`, "success");
                } catch {
                  toast("Download failed", "error");
                }
              }}
            >
              {fmt.toUpperCase()}
            </Btn>
          ))}
          <Btn
            variant="ghost"
            size="sm"
            onClick={async () => {
              try {
                await copyImageToClipboard(image.url);
                toast("Copied to clipboard", "success");
              } catch {
                toast("Clipboard not supported", "error");
              }
            }}
          >
            Copy
          </Btn>
        </div>
      </div>
    </div>
  );
}
