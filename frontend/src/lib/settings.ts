import { API_URL } from "./auth";
import { isRecord } from "./guards";

export type Settings = { youtubeChannelUrl: string | null };
export type ChannelVideo = {
  videoId: string;
  title: string | null;
  url: string;
  thumbnailUrl: string | null;
  durationSeconds: number | null;
};
export type RecentLives =
  | { kind: "ok"; items: ChannelVideo[] }
  | { kind: "noChannel" }
  | { kind: "signedOut" }
  | { kind: "failed" };

function isSettings(body: unknown): body is Settings {
  return isRecord(body) && (typeof body.youtubeChannelUrl === "string" || body.youtubeChannelUrl === null);
}

function isChannelVideo(body: unknown): body is ChannelVideo {
  return isRecord(body) &&
    typeof body.videoId === "string" &&
    (typeof body.title === "string" || body.title === null) &&
    typeof body.url === "string" &&
    (typeof body.thumbnailUrl === "string" || body.thumbnailUrl === null) &&
    (typeof body.durationSeconds === "number" || body.durationSeconds === null);
}

export async function fetchSettings(): Promise<Settings | null> {
  try {
    const response = await fetch(`${API_URL}/settings`, { credentials: "include" });
    if (response.status !== 200) return null;
    const body: unknown = await response.json();
    return isSettings(body) ? body : null;
  } catch {
    return null;
  }
}

export async function saveSettings(url: string | null): Promise<
  { kind: "ok"; settings: Settings } | { kind: "invalid" } | { kind: "failed" }
> {
  try {
    const response = await fetch(`${API_URL}/settings`, {
      method: "PUT",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ youtubeChannelUrl: url }),
    });
    if (response.status === 422) return { kind: "invalid" };
    if (response.status !== 200) return { kind: "failed" };
    const body: unknown = await response.json();
    return isSettings(body) ? { kind: "ok", settings: body } : { kind: "failed" };
  } catch {
    return { kind: "failed" };
  }
}

export async function fetchRecentLives(): Promise<RecentLives> {
  try {
    const response = await fetch(`${API_URL}/settings/recent-lives`, { credentials: "include" });
    if (response.status === 401) return { kind: "signedOut" };
    if (response.status !== 200) return { kind: "failed" };
    const body: unknown = await response.json();
    if (isRecord(body) && typeof body.channelSet === "boolean" && Array.isArray(body.items) && body.items.every(isChannelVideo)) {
      return body.channelSet ? { kind: "ok", items: body.items } : { kind: "noChannel" };
    }
    return { kind: "failed" };
  } catch {
    return { kind: "failed" };
  }
}
