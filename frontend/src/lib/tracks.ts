import { API_URL } from "./auth";
import { isRecord } from "./guards";

const TRACK_METHODS = ["manual", "segment", "embedding"] as const;

export type TrackKind = "song" | "chapter";

export type TrackSuggestion = { id: string; title: string; artist: string; score?: number | null; lowConfidence?: boolean };

// One tracklist line: the API's `TrackOut` (specs/012).
export type Track = {
  kind: TrackKind;
  id: number;
  startTime: number;
  endTime: number | null;
  title: string | null; // null = a candidate that has no song name yet
  artist: string | null;
  note: string | null; // a short memo (specs/026), null = none
  confidence: number | null;
  method: (typeof TRACK_METHODS)[number];
  suggestions?: TrackSuggestion[];
};

export function matchesTrackQuery(track: Track, query: string): boolean {
  const q = query.trim().toLowerCase();
  if (q === "") return true;
  if (track.title === null) return false;
  return track.title.toLowerCase().includes(q) || (track.artist !== null && track.artist.toLowerCase().includes(q));
}

const isNumberOrNull = (value: unknown) => value === null || typeof value === "number";
const isStringOrNull = (value: unknown) => value === null || typeof value === "string";

function isTrackSuggestion(value: unknown): value is TrackSuggestion {
  return isRecord(value) &&
    typeof value.id === "string" &&
    typeof value.title === "string" &&
    typeof value.artist === "string" &&
    (value.score === undefined || value.score === null || (typeof value.score === "number" && Number.isFinite(value.score))) &&
    (value.lowConfidence === undefined || typeof value.lowConfidence === "boolean");
}

// Narrows a `TrackOut` (CONTRIBUTING.md 3.1: no unchecked `as` on API responses).
export function isTrack(value: unknown): value is Track {
  return (
    isRecord(value) &&
    (value.kind === "song" || value.kind === "chapter") &&
    typeof value.id === "number" &&
    typeof value.startTime === "number" &&
    isNumberOrNull(value.endTime) &&
    isStringOrNull(value.title) &&
    isStringOrNull(value.artist) &&
    isStringOrNull(value.note) &&
    isNumberOrNull(value.confidence) &&
    TRACK_METHODS.some((method) => method === value.method) &&
    (value.suggestions === undefined || (Array.isArray(value.suggestions) && value.suggestions.every(isTrackSuggestion)))
  );
}

export function isTrackList(value: unknown): value is Track[] {
  return Array.isArray(value) && value.every(isTrack);
}

// Total time sung (W-52): song lengths with an end time, excluding chapter markers.
export function singingSeconds(tracks: Track[]): number {
  return tracks.reduce((sum, track) => sum + (track.kind === "chapter" || track.endTime === null ? 0 : track.endTime - track.startTime), 0);
}

// The API's order (specs/012): start time, then id. Returns a new array.
export function sortTracks(tracks: Track[]): Track[] {
  return [...tracks].sort((a, b) => a.startTime - b.startTime || a.id - b.id);
}

// Which track (if any) is playing at `time` (specs/029): a track's range is [startTime, endTime). A track with
// no end time runs until the next track's start, or `durationSeconds` if it is the last one, or forever if that
// is unknown too (sorts its own input, so callers need not pre-sort).
export function trackAtTime(tracks: Track[], time: number, durationSeconds: number | null): Track | null {
  const sorted = sortTracks(tracks);
  for (let i = 0; i < sorted.length; i++) {
    const track = sorted[i];
    const end = track.endTime ?? sorted[i + 1]?.startTime ?? durationSeconds ?? Infinity;
    if (time >= track.startTime && time < end) return track;
  }
  return null;
}

// Only the keys to send: a key left out means "no change" on PATCH and "not given" on POST (specs/012).
export type TrackCreateBody = { kind?: TrackKind; startTime: number; endTime?: number; title: string; artist?: string; note?: string };
export type TrackUpdateBody = {
  kind?: TrackKind;
  startTime?: number;
  endTime?: number | null;
  title?: string;
  artist?: string | null;
  note?: string | null;
};

// What a create or update gives back: the saved track, a message for the user in Korean (422), or nothing usable.
export type TrackResult = { kind: "ok"; track: Track } | { kind: "invalid"; message: string } | { kind: "failed" };

const GENERIC_INVALID = "입력값을 확인해 주세요";

// The server's English `detail` strings are its API (specs/012); this is the only place they become what the user reads.
// A Map, so a name like "constructor" is not found on the prototype.
const VALIDATION_MESSAGES = new Map([
  ["endTime must be greater than startTime", "끝 시각은 시작 시각보다 늦어야 해요"],
  ["startTime must be less than the video duration", "시작 시각이 영상 길이를 넘어요"],
  ["endTime must not exceed the video duration", "끝 시각이 영상 길이를 넘어요"],
]);

// 422 has two shapes (specs/012): a string `detail` from a domain rule, an array from request validation.
// A string the table above does not know gets the generic message: an untranslated server string is never shown.
function invalid(body: unknown): TrackResult {
  if (!isRecord(body)) return { kind: "failed" };
  if (typeof body.detail === "string") {
    return { kind: "invalid", message: VALIDATION_MESSAGES.get(body.detail) ?? GENERIC_INVALID };
  }
  return Array.isArray(body.detail) ? { kind: "invalid", message: GENERIC_INVALID } : { kind: "failed" };
}

// What to tell the user about a request that did not save the track.
export function failureMessage(result: Exclude<TrackResult, { kind: "ok" }>): string {
  return result.kind === "invalid" ? result.message : "트랙을 저장하지 못했어요";
}

async function requestTrack(method: "POST" | "PATCH", path: string, payload: TrackCreateBody | TrackUpdateBody | { suggestionId: string }): Promise<TrackResult> {
  try {
    const res = await fetch(`${API_URL}${path}`, {
      method,
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const body: unknown = await res.json();
    if (res.status === 422) return invalid(body);
    return res.ok && isTrack(body) ? { kind: "ok", track: body } : { kind: "failed" };
  } catch {
    return { kind: "failed" };
  }
}

export function createTrack(jobId: number, body: TrackCreateBody): Promise<TrackResult> {
  return requestTrack("POST", `/jobs/${jobId}/tracks`, body);
}

export function updateTrack(jobId: number, trackId: number, body: TrackUpdateBody): Promise<TrackResult> {
  return requestTrack("PATCH", `/jobs/${jobId}/tracks/${trackId}`, body);
}

export function confirmTrackSuggestion(jobId: number, trackId: number, suggestionId: string): Promise<TrackResult> {
  return requestTrack("POST", "/jobs/" + jobId + "/tracks/" + trackId + "/confirm-suggestion", { suggestionId });
}

// True when the API answered 204.
export async function deleteTrack(jobId: number, trackId: number): Promise<boolean> {
  try {
    const res = await fetch(`${API_URL}/jobs/${jobId}/tracks/${trackId}`, { method: "DELETE", credentials: "include" });
    return res.status === 204;
  } catch {
    return false;
  }
}
