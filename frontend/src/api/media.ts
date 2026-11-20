import { api } from "@/api/client";
import type { S } from "@/api/types";

export type MediaKind = "image" | "audio" | "video";
export type Crop = S["Crop"];

export type Media = S["MediaOut"];

export type MediaLinkIn = { kind: MediaKind; url: string; startS?: number; endS?: number };
export type MediaUpdate = Partial<{
  startS: number | null;
  endS: number | null;
  crop: Crop | null;
  displayWidth: number;
  hideVideo: boolean;
}>;

export const linkMedia = (data: MediaLinkIn) => api<Media>("/media-items/link", { json: data });

export function uploadMedia(file: File, kind: MediaKind) {
  const form = new FormData();
  form.append("kind", kind);
  form.append("file", file);
  return api<Media>("/media-items/upload", { form });
}

export const updateMedia = (id: string, data: MediaUpdate) =>
  api<Media>(`/media-items/${id}`, { method: "PATCH", json: data });
