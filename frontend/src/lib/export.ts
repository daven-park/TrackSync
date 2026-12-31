import { formatTimestamp, hoursFor } from "./timecode";

// docs/contracts/domains/export.md. `Track` (lib/tracks.ts) fits `ExportTrack` as it is.
export type ExportSuggestion = { title: string; artist: string; score?: number | null; lowConfidence?: boolean };

export type ExportTrack = {
  kind: "song" | "chapter";
  startTime: number;
  endTime: number | null;
  title: string | null;
  artist: string | null;
  note: string | null; // specs/026, appended in parentheses to the comment line only
  confidence: number | null;
  suggestions?: readonly ExportSuggestion[];
};

export type ExportInput = {
  tracks: ExportTrack[];
  durationSeconds: number | null;
  sourceTitle: string | null;
};

export type CommentFormat = "standard" | "bracket" | "title-first" | "markdown";
export type CommentOptions = { includeSuggestions?: boolean };
export const COMMENT_FORMATS: { value: CommentFormat; label: string }[] = [
  { value: "standard", label: "00:00 가수 - 제목" },
  { value: "bracket", label: "[00:00] 가수 - 제목" },
  { value: "title-first", label: "00:00 제목 / 가수" },
  { value: "markdown", label: "Markdown 목록" },
];

const byStart = (a: { startTime: number }, b: { startTime: number }) => a.startTime - b.startTime;

export function confidentSuggestion(track: ExportTrack): ExportSuggestion | null {
  if (track.title !== null) return null;
  const top = track.suggestions?.[0];
  return top && typeof top.score === "number" && top.lowConfidence !== true ? top : null;
}

// One line per titled track in the chosen style, by start time
// (the sort is stable, so equal starts keep their order).
export function formatComment({ tracks, durationSeconds }: ExportInput, format: CommentFormat = "standard", options: CommentOptions = {}): string {
  const songs = tracks
    .flatMap((track) => {
      const { startTime, note, kind } = track;
      let { title, artist } = track;
      if (title === null && options.includeSuggestions === true) {
        const suggestion = confidentSuggestion(track);
        if (suggestion) {
          title = suggestion.title;
          artist = suggestion.artist || null;
        }
      }
      if (title === null) return [];
      const text = kind === "chapter" ? `🎙️ ${title}` : artist ? format === "title-first" ? `${title} / ${artist}` : `${artist} - ${title}` : title;
      return [{ startTime, text: note ? `${text} (${note})` : text }];
    })
    .sort(byStart);
  const useHours = hoursFor(durationSeconds, songs.map((song) => song.startTime));
  return songs.map((song) => {
    const time = formatTimestamp(song.startTime, useHours);
    const prefix = format === "bracket" ? `[${time}]` : format === "markdown" ? `- **${time}**` : time;
    return `${prefix} ${song.text}`;
  }).join("\n");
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
