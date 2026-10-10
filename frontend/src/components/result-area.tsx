// 013 fills this with the track list and 014 with the export; for now it only says the analysis is over.
export function ResultArea() {
  return (
    <section aria-label="분석 결과" className="rounded-2xl border border-outline-variant bg-surface-container-low p-4">
      <p className="text-on-surface">처리가 끝났어요</p>
    </section>
  );
}
