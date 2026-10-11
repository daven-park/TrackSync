// What to tell the user when `parseTimestamp` gives null.
export const TIMESTAMP_FORMAT_ERROR = "시각은 00:14:32 또는 14:32 형식으로 입력해 주세요";

const pad = (n: number) => String(n).padStart(2, "0");

// "H:MM:SS", "MM:SS" or "SS" (specs/013 R1). Seconds and minutes run 0-59, hours are unbounded; anything else is null.
export function parseTimestamp(text: string): number | null {
  const parts = text.trim().split(":");
  if (parts.length > 3 || !parts.every((part) => /^\d+$/.test(part))) return null;
  const [seconds, minutes = 0, hours = 0] = parts.map(Number).reverse();
  if (seconds > 59 || minutes > 59) return null;
  const total = hours * 3600 + minutes * 60 + seconds;
  return Number.isSafeInteger(total) ? total : null;
}

// Whole seconds only. `useHours` gives "HH:MM:SS"; without it minutes may pass 59 ("75:10").
export function formatTimestamp(seconds: number, useHours: boolean): string {
  const whole = Math.floor(seconds);
  const minutes = Math.floor(whole / 60);
  return useHours
    ? `${pad(Math.floor(minutes / 60))}:${pad(minutes % 60)}:${pad(whole % 60)}`
    : `${pad(minutes)}:${pad(whole % 60)}`;
}

// The same format for a whole list (docs/contracts/domains/export.md): hours when the video runs an hour or more,
// and when its length is unknown, when the latest start does.
export function useHoursFor(durationSeconds: number | null, startTimes: number[]): boolean {
  return (durationSeconds ?? Math.max(0, ...startTimes)) >= 3600;
}

// A track's length: "3:42" (minutes from one digit, whole seconds).
export function formatLength(seconds: number): string {
  const whole = Math.floor(seconds);
  return `${Math.floor(whole / 60)}:${pad(whole % 60)}`;
}
