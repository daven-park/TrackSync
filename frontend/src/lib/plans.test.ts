import { describe, expect, it } from "vitest";
import { formatWon, PLANS, yearlyMonthly, yearlyTotal } from "./plans";

describe("plans", () => {
  it("defines the three plans with their contracted prices, status and copy", () => {
    expect(PLANS).toEqual([
      {
        id: "free", name: "Free", tier: "지금 쓰는 플랜", price: 0, status: "current",
        description: "TrackSync가 학습한 표준 모델로 노래방송 다시보기의 타임라인을 정리해요.",
        features: ["YouTube 링크·파일 분석 (파일 500MB 이하)", "노래 구간 자동 감지 (표준 모델)", "트랙 편집·직접 추가", "댓글 형식 4종 복사 · TXT/CSV 내려받기", "공유 링크", "감지 구간·음량 파형", "실시간 스트림 모니터 (동시 1개 · 최대 8시간)"],
      },
      {
        id: "pro", name: "Creator Pro", tier: "추천", price: 19000, status: "coming",
        description: "더 정밀하게 튜닝한 곡 인식 모델로 분석해요.",
        features: ["Free의 모든 기능", "튜닝한 상위 곡 인식 모델", "고도화 서비스 우선 제공"],
      },
      {
        id: "studio", name: "Studio / Agency", tier: "팀·MCN", price: 49000, status: "coming",
        description: "여러 채널을 함께 운영하는 팀을 위한 플랜이에요. 구성은 문의로 안내해요.",
        features: ["Creator Pro의 모든 기능", "팀·여러 채널 운영 상담"],
      },
    ]);
  });

  it("calculates discounted yearly prices and formats won", () => {
    expect(yearlyMonthly(19000)).toBe(15200);
    expect(yearlyTotal(19000)).toBe(182400);
    expect(yearlyMonthly(49000)).toBe(39200);
    expect(yearlyTotal(49000)).toBe(470400);
    expect(yearlyMonthly(0)).toBe(0);
    expect(yearlyTotal(0)).toBe(0);
    expect(yearlyMonthly(19050)).toBe(15200);
    expect(yearlyMonthly(19075)).toBe(15300);
    expect(formatWon(19000)).toBe("₩19,000");
    expect(formatWon(0)).toBe("₩0");
  });
});
