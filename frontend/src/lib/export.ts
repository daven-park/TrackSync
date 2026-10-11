// `useHoursFor` is a plain function, not a hook; the alias keeps react-hooks/rules-of-hooks from reading its name as one.
import { formatTimestamp, useHoursFor as hoursFor } from "./timecode";

// docs/contracts/domains/export.md. `Track` (lib/tracks.ts) fits `ExportTrack` as it is.
export type ExportTrack = {
  startTime: number;
  endTime: number | null;
  title: string | null;
  artist: string | null;
  confidence: number | null;
};

export type ExportInput = {
  tracks: ExportTrack[];
  durationSeconds: number | null;
  sourceTitle: string | null;
};

// One line per track, "00:14:32 아티스트 - 곡명", by start time (the sort is stable, so equal starts keep their order).
export function formatComment({ tracks, durationSeconds }: ExportInput): string {
  const sorted = [...tracks].sort((a, b) => a.startTime - b.startTime);
  const useHours = hoursFor(durationSeconds, sorted.map((track) => track.startTime));
  return sorted.map((track) => `${formatTimestamp(track.startTime, useHours)} ${track.artist} - ${track.title}`).join("\n");
}
