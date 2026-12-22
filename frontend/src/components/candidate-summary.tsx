import type { Track } from "@/lib/tracks";

export function CandidateSummary({
  tracks,
  recognitionEnabled,
}: {
  tracks: Track[];
  recognitionEnabled: boolean | null;
}) {
  const candidates = tracks.filter((t) => t.kind === "song" && t.method === "segment").length;
  const untitled = tracks.filter((t) => t.kind === "song" && t.title === null).length;
  if (candidates === 0 && untitled === 0) return null;

  const recognition = recognitionEnabled === null
    ? "자동 식별 여부 미기록"
    : recognitionEnabled
      ? "자동 곡명 식별이 켜져 있어요. 추천 곡이 있으면 트랙에서 골라 확정할 수 있어요."
      : "자동 곡명 식별은 지금 꺼져 있어요.";

  return (
    <section
      aria-label="후보 안내"
      className="rounded-lg border border-outline-variant bg-surface-container-low p-3 text-sm text-on-surface-variant flex flex-col gap-1.5"
    >
      <p>
        <strong className="text-on-surface">가창 후보 {candidates}개 · 곡명 미확인 {untitled}개</strong>
      </p>
      <p>{recognition}</p>
      {untitled > 0 && (
        <>
          <p>곡명은 트랙의 수정 버튼(연필)을 눌러 직접 입력해요.</p>
          <p>곡명이 없는 트랙은 댓글 복사와 TXT에서 빠져요. CSV에는 모두 들어가요.</p>
        </>
      )}
    </section>
  );
}
