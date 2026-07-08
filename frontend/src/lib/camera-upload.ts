/** Camera / gallery upload helper for mobile — Studio, assets, chat. */

import { api } from "@/lib/api";

export type UploadTarget = "assets" | "chat";

export async function uploadFromFile(
  file: File,
  opts: { clientId?: string; folder?: string; target?: UploadTarget }
): Promise<{ assetId: string; url?: string }> {
  const form = new FormData();
  form.append("file", file);
  const params: Record<string, string> = {};
  if (opts.clientId) params.clientId = opts.clientId;
  if (opts.folder) params.folder = opts.folder;
  else if (opts.target === "chat") params.folder = "chat-attachments";

  const { data } = await api.post<{ _id: string; url?: string }>("/assets/upload", form, {
    params,
    headers: { "Content-Type": "multipart/form-data" },
  });
  return { assetId: data._id, url: data.url };
}

/** Open native camera or gallery picker on mobile. */
export function pickImageFromDevice(onPick: (file: File) => void): void {
  const input = document.createElement("input");
  input.type = "file";
  input.accept = "image/*";
  input.capture = "environment";
  input.onchange = () => {
    const file = input.files?.[0];
    if (file) onPick(file);
  };
  input.click();
}

export function pickFromGallery(onPick: (file: File) => void): void {
  const input = document.createElement("input");
  input.type = "file";
  input.accept = "image/*,video/*,.pdf,.doc,.docx,.txt,.md,.csv";
  input.multiple = false;
  input.onchange = () => {
    const file = input.files?.[0];
    if (file) onPick(file);
  };
  input.click();
}
