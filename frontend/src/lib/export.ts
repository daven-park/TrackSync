import { formatTimestamp, hoursFor } from "./timecode";

// docs/contracts/domains/export.md. `Track` (lib/tracks.ts) fits `ExportTrack` as it is.
export type ExportTrack = {
  kind: "song" | "chapter";
  startTime: number;
  endTime: number | null;
  title: string | null;
  artist: string | null;
  note: string | null; // specs/026, appended in parentheses to the comment line only
  confidence: number | null;
};

export type ExportInput = {
  tracks: ExportTrack[];
  durationSeconds: number | null;
  sourceTitle: string | null;
};

const byStart = (a: { startTime: number }, b: { startTime: number }) => a.startTime - b.startTime;

// One line per track that has a song name, "00:14:32 아티스트 - 곡명" ("00:14:32 곡명" without an artist), by start time
// (the sort is stable, so equal starts keep their order).
export function formatComment({ tracks, durationSeconds }: ExportInput): string {
  const songs = tracks
    .flatMap(({ startTime, title, artist, note, kind }) => {
      if (title === null) return [];
      const text = kind === "chapter" ? `🎙️ ${title}` : artist ? `${artist} - ${title}` : title;
      return [{ startTime, text: note ? `${text} (${note})` : text }];
    })
    .sort(byStart);
  const useHours = hoursFor(durationSeconds, songs.map((song) => song.startTime));
  return songs.map((song) => `${formatTimestamp(song.startTime, useHours)} ${song.text}`).join("\n");
}

// RFC 4180: a value with a comma, a quote or a line break is quoted, and its quotes are doubled.
const csvCell = (value: string) => (/[",\r\n]/.test(value) ? `"${value.replaceAll('"', '""')}"` : value);

// Every track, candidates included, so a spreadsheet can fill in the missing names. The BOM keeps Excel from garbling Korean.
export function toCsv({ tracks, durationSeconds }: ExportInput): string {
  const sorted = [...tracks].sort(byStart);
  const useHours = hoursFor(durationSeconds, sorted.map((track) => track.startTime));
  const time = (seconds: number) => formatTimestamp(seconds, useHours);
  const rows = sorted.map((track) => [
    time(track.startTime),
    track.endTime === null ? "" : time(track.endTime),
    track.artist ?? "",
    track.title ?? "",
    track.confidence === null ? "" : String(track.confidence),
  ]);
  return `\uFEFF${[["start", "end", "artist", "title", "confidence"], ...rows].map((row) => row.map(csvCell).join(",")).join("\r\n")}`;
}

// "<title>-tracklist.txt": characters a file name cannot hold become "_", and the title is cut at 100 characters.
export function exportFileName(sourceTitle: string | null, ext: "txt" | "csv"): string {
  if (sourceTitle === null) return `tracklist.${ext}`;
  const safe = sourceTitle.replace(/[/\\:*?"<>|\p{Cc}]/gu, "_");
  return `${Array.from(safe).slice(0, 100).join("")}-tracklist.${ext}`;
}
