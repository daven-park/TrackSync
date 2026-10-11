import { isRecord } from "./guards";

const TRACK_METHODS = ["manual", "segment", "embedding"] as const;

// One tracklist line: the API's `TrackOut` (specs/012).
export type Track = {
  id: number;
  startTime: number;
  endTime: number | null;
  title: string | null; // null = a candidate that has no song name yet
  artist: string | null;
  confidence: number | null;
  method: (typeof TRACK_METHODS)[number];
};

const isNumberOrNull = (value: unknown) => value === null || typeof value === "number";
const isStringOrNull = (value: unknown) => value === null || typeof value === "string";

// Narrows a `TrackOut` (CONTRIBUTING.md 3.1: no unchecked `as` on API responses).
export function isTrack(value: unknown): value is Track {
  return (
    isRecord(value) &&
    typeof value.id === "number" &&
    typeof value.startTime === "number" &&
    isNumberOrNull(value.endTime) &&
    isStringOrNull(value.title) &&
    isStringOrNull(value.artist) &&
    isNumberOrNull(value.confidence) &&
    TRACK_METHODS.some((method) => method === value.method)
  );
}

export function isTrackList(value: unknown): value is Track[] {
  return Array.isArray(value) && value.every(isTrack);
}

// The API's order (specs/012): start time, then id. Returns a new array.
export function sortTracks(tracks: Track[]): Track[] {
  return [...tracks].sort((a, b) => a.startTime - b.startTime || a.id - b.id);
}
