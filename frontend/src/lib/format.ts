const pad = (n: number) => String(n).padStart(2, "0");

// An API timestamp is ISO-8601 with a UTC marker (docs/contracts/README.md), so `Date` reads it as an instant
// and this shows it in the viewer's local time as "YYYY.MM.DD HH:mm".
export function formatDateTime(iso: string): string {
  const date = new Date(iso);
  return `${date.getFullYear()}.${pad(date.getMonth() + 1)}.${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export function formatDuration(seconds: number | null): string {
  if (seconds === null) return "—";
  const minutes = Math.floor(seconds / 60);
  return minutes >= 60 ? `${Math.floor(minutes / 60)}시간 ${minutes % 60}분` : `${minutes}분`;
}
