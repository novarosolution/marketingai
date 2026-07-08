import { api } from "@/lib/api";
import type { Asset } from "@/lib/types";

export type ChatUploadResult = {
  assetId: string;
  name: string;
  url?: string;
  thumbnailUrl?: string;
  mimeType: string;
  sizeBytes: number;
};

function isDocFile(name: string, mime: string) {
  return (
    mime.startsWith("text/") ||
    /\.(pdf|docx?|txt|md|csv|xlsx?)$/i.test(name)
  );
}

function isImageFile(mime: string) {
  return mime.startsWith("image/");
}

/** Upload a chat attachment; extracts doc text and runs vision on images when allowed. */
export async function uploadChatAttachment(
  file: File,
  clientId: string,
  onProgress?: (pct: number) => void
): Promise<ChatUploadResult> {
  onProgress?.(10);
  const form = new FormData();
  form.append("file", file);
  const isDoc = isDocFile(file.name, file.type);
  const params: Record<string, string> = {
    clientId,
    folder: "chat-attachments",
  };
  if (isDoc) params.ingestBrain = "true";

  const { data } = await api.post<Asset>("/assets/upload", form, {
    params,
    headers: { "Content-Type": "multipart/form-data" },
    onUploadProgress: (e) => {
      if (e.total) onProgress?.(10 + Math.round((e.loaded / e.total) * 70));
    },
  });

  onProgress?.(85);

  if (isImageFile(file.type)) {
    try {
      await api.post(`/assets/${data._id}/analyze`);
    } catch {
      /* vision optional — member role or limits may block */
    }
  }

  onProgress?.(100);

  return {
    assetId: data._id,
    name: data.name,
    url: data.url,
    thumbnailUrl: data.thumbnailUrl,
    mimeType: data.mimeType ?? file.type,
    sizeBytes: data.sizeBytes ?? file.size,
  };
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function fileTypeLabel(mime: string, name: string): string {
  if (mime.startsWith("image/")) return "Image";
  if (mime.startsWith("audio/")) return "Audio";
  if (/\.(pdf)$/i.test(name)) return "PDF";
  if (/\.(docx?|txt|md)$/i.test(name)) return "Doc";
  if (/\.(csv|xlsx?)$/i.test(name)) return "Sheet";
  return "File";
}
