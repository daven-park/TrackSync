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

// One line per track that has a song name, "00:14:32 아티스트 - 곡명" ("00:14:32 곡명" without an artist), by start time
// (the sort is stable, so equal starts keep their order).
export function formatComment({ tracks, durationSeconds }: ExportInput): string {
  const songs = tracks
    .flatMap(({ startTime, title, artist }) => (title === null ? [] : [{ startTime, text: artist ? `${artist} - ${title}` : title }]))
    .sort((a, b) => a.startTime - b.startTime);
  const useHours = hoursFor(durationSeconds, songs.map((song) => song.startTime));
  return songs.map((song) => `${formatTimestamp(song.startTime, useHours)} ${song.text}`).join("\n");
}
