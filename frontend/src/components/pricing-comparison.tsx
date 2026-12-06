import { CARD } from "./ui";

const ROWS = [
  ["곡 인식 모델", "표준 모델", "튜닝한 상위 모델", "튜닝한 상위 모델"],
  ["분석할 수 있는 파일", "YouTube 링크 · 파일 500MB 이하", "출시 때 안내", "출시 때 안내"],
  ["댓글 형식·내보내기", "4종 · TXT/CSV", "4종 · TXT/CSV", "4종 · TXT/CSV"],
  ["공유 링크", "지원", "지원", "지원"],
  ["감지 구간·음량 파형", "지원", "지원", "지원"],
  ["실시간 스트림 모니터", "동시 1개 · 최대 8시간", "출시 때 안내", "출시 때 안내"],
];

export function PricingComparison() {
  return (
    <section aria-label="기능 비교" className="flex flex-col gap-4">
      <h2 className="text-2xl font-bold text-on-surface">기능 비교</h2>
      <div className={`overflow-x-auto ${CARD}`}>
        <table className="min-w-[40rem] w-full text-sm">
          <thead className="bg-surface-container-low text-on-surface">
            <tr>
              {["기능", "Free", "Creator Pro", "Studio"].map((column) => (
                <th key={column} scope="col" className="px-4 py-3 text-left font-semibold">{column}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ROWS.map(([feature, ...values]) => (
              <tr key={feature} className="border-t border-outline-variant">
                <th scope="row" className="px-4 py-3 text-left font-semibold text-on-surface">{feature}</th>
                {values.map((value, index) => (
                  <td key={index} className="px-4 py-3 text-on-surface-variant">{value}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
