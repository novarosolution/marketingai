/** Client-side download helpers for Studio exports. */

import { apiUrl } from "@/lib/api-base";
import { authHeaders } from "@/lib/auth-token";

export function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function downloadText(content: string, filename: string, mime = "text/plain") {
  downloadBlob(new Blob([content], { type: mime }), filename);
}

export async function downloadImageAsset(
  assetId: string,
  fmt: "png" | "jpg" | "webp" = "png",
  scale = 1
) {
  const res = await fetch(
    apiUrl(`/api/studio/download-image/${assetId}?fmt=${fmt}&scale=${scale}`),
    { credentials: "include", headers: authHeaders() }
  );
  if (!res.ok) throw new Error("Download failed");
  const blob = await res.blob();
  downloadBlob(blob, `studio-${assetId}.${fmt}`);
  return blob;
}

export async function downloadTextExport(content: string, fmt: "txt" | "md" | "json") {
  const res = await fetch(apiUrl("/api/studio/export-text"), {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ content, fmt }),
  });
  if (!res.ok) throw new Error("Export failed");
  const blob = await res.blob();
  const ext = fmt === "json" ? "json" : fmt === "md" ? "md" : "txt";
  downloadBlob(blob, `studio-export.${ext}`);
}

export async function downloadImagesZip(assetIds: string[]) {
  const res = await fetch(apiUrl("/api/studio/download-zip"), {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ assetIds }),
  });
  if (!res.ok) throw new Error("ZIP download failed");
  const blob = await res.blob();
  downloadBlob(blob, "studio-images.zip");
  return blob;
}

export async function copyImageToClipboard(imageUrl: string) {
  const res = await fetch(imageUrl, { credentials: "include" });
  const blob = await res.blob();
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const item = new ClipboardItem({ [blob.type]: blob } as any);
  await navigator.clipboard.write([item]);
}
