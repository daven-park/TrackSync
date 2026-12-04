import { API_URL } from "./auth";
import { isRecord } from "./guards";
import { isPlatform, type Platform } from "@/components/platform-badge";

export type ShareState = { kind: "ok"; token: string | null } | { kind: "failed" };

async function requestShare(jobId: number, method: "GET" | "POST"): Promise<ShareState> {
  try {
    const response = await fetch(`${API_URL}/jobs/${jobId}/share`, { method, credentials: "include" });
    if (response.status !== 200) return { kind: "failed" };
    const body: unknown = await response.json();
    if (isRecord(body) && (body.token === null || typeof body.token === "string")) {
      return { kind: "ok", token: body.token };
    }
    return { kind: "failed" };
  } catch {
    return { kind: "failed" };
  }
}

export function fetchShare(jobId: number): Promise<ShareState> {
  return requestShare(jobId, "GET");
}

export function createShare(jobId: number): Promise<ShareState> {
  return requestShare(jobId, "POST");
}

export async function deleteShare(jobId: number): Promise<boolean> {
  try {
    const response = await fetch(`${API_URL}/jobs/${jobId}/share`, { method: "DELETE", credentials: "include" });
    return response.status === 204;
  } catch {
    return false;
  }
}

export function shareUrl(token: string): string {
  return `${window.location.origin}/shared/${token}`;
}

export type SharedTrack = {
  kind: "song" | "chapter";
  startTime: number;
  endTime: number | null;
  title: string;
  artist: string | null;
  note: string | null;
};
export type SharedTimeline = {
  sourceTitle: string | null;
  platform: Platform | null;
  channelName: string | null;
  durationSeconds: number | null;
  tracks: SharedTrack[];
};
export type SharedResult = { kind: "ok"; timeline: SharedTimeline } | { kind: "notFound" } | { kind: "failed" };

const isStringOrNull = (value: unknown) => value === null || typeof value === "string";
const isNumberOrNull = (value: unknown) => value === null || typeof value === "number";

function isSharedTrack(value: unknown): value is SharedTrack {
  return isRecord(value) &&
    (value.kind === "song" || value.kind === "chapter") &&
    typeof value.startTime === "number" &&
    isNumberOrNull(value.endTime) &&
    typeof value.title === "string" &&
    isStringOrNull(value.artist) &&
    isStringOrNull(value.note);
}

function isSharedTimeline(value: unknown): value is SharedTimeline {
  return isRecord(value) &&
    isStringOrNull(value.sourceTitle) &&
    (value.platform === null || isPlatform(value.platform)) &&
    isStringOrNull(value.channelName) &&
    isNumberOrNull(value.durationSeconds) &&
    Array.isArray(value.tracks) && value.tracks.every(isSharedTrack);
}

export async function fetchSharedTimeline(token: string): Promise<SharedResult> {
  try {
    const response = await fetch(`${API_URL}/shared/${encodeURIComponent(token)}`, { method: "GET" });
    if (response.status === 404) return { kind: "notFound" };
    if (response.status !== 200) return { kind: "failed" };
    const body: unknown = await response.json();
    return isSharedTimeline(body) ? { kind: "ok", timeline: body } : { kind: "failed" };
  } catch {
    return { kind: "failed" };
  }
}
