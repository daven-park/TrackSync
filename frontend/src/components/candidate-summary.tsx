import type { Track } from "@/lib/tracks";

export function CandidateSummary({ tracks }: { tracks: Track[] }) {
  const candidates = tracks.filter((t) => t.kind === "song" && t.method === "segment").length;
  const untitled = tracks.filter((t) => t.kind === "song" && t.title === null).length;
  if (candidates === 0 && untitled === 0) return null;

  return (
    <section aria-label="후보 안내" className="text-sm font-medium text-on-surface-variant">
      가창 후보 {candidates}개 · 곡명 미확인 {untitled}개
    </section>
  );
}
