"use client";

import { useCallback, useState } from "react";
import { uploadChatAttachment, type ChatUploadResult } from "@/lib/chat-upload";
import { getErrorMessage } from "@/contexts/toast-context";

export type ChatAttachmentState = {
  localId: string;
  file: File;
  status: "uploading" | "ready" | "error";
  progress: number;
  assetId?: string;
  previewUrl?: string;
  result?: ChatUploadResult;
  error?: string;
};

export function useChatAttachments(clientId: string | null) {
  const [items, setItems] = useState<ChatAttachmentState[]>([]);

  const assetIds = items
    .filter((i) => i.status === "ready" && i.assetId)
    .map((i) => i.assetId!);

  const uploading = items.some((i) => i.status === "uploading");

  const addFiles = useCallback(
    async (files: File[]) => {
      if (!clientId) return;
      for (const file of files) {
        const localId = `${Date.now()}-${Math.random().toString(36).slice(2)}`;
        const previewUrl = file.type.startsWith("image/")
          ? URL.createObjectURL(file)
          : undefined;

        setItems((prev) => [
          ...prev,
          { localId, file, status: "uploading", progress: 0, previewUrl },
        ]);

        try {
          const result = await uploadChatAttachment(file, clientId, (progress) => {
            setItems((prev) =>
              prev.map((i) => (i.localId === localId ? { ...i, progress } : i))
            );
          });
          setItems((prev) =>
            prev.map((i) =>
              i.localId === localId
                ? {
                    ...i,
                    status: "ready",
                    progress: 100,
                    assetId: result.assetId,
                    result,
                    previewUrl: result.thumbnailUrl || result.url || i.previewUrl,
                  }
                : i
            )
          );
        } catch (e) {
          setItems((prev) =>
            prev.map((i) =>
              i.localId === localId
                ? { ...i, status: "error", error: getErrorMessage(e) }
                : i
            )
          );
        }
      }
    },
    [clientId]
  );

  const remove = useCallback((localId: string) => {
    setItems((prev) => {
      const item = prev.find((i) => i.localId === localId);
      if (item?.previewUrl?.startsWith("blob:")) URL.revokeObjectURL(item.previewUrl);
      return prev.filter((i) => i.localId !== localId);
    });
  }, []);

  const clear = useCallback(() => {
    setItems((prev) => {
      prev.forEach((i) => {
        if (i.previewUrl?.startsWith("blob:")) URL.revokeObjectURL(i.previewUrl);
      });
      return [];
    });
  }, []);

  return { items, assetIds, uploading, addFiles, remove, clear };
}
