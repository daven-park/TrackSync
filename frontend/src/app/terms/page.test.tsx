import { render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import Page from "./page";

it("shows the draft notice, update date and contracted sections", () => {
  render(<Page />);
  expect(screen.getByRole("main")).toHaveClass("mx-auto", "max-w-3xl", "p-4", "md:p-8", "break-keep");
  const badge = screen.getByText("법률 검토 전 초안");
  expect(badge.tagName).toBe("P");
  expect(badge).toHaveClass("rounded-full", "border", "border-warning", "px-3", "py-1", "text-xs", "font-semibold", "text-warning", "w-fit");
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("이용약관(초안)");
  expect(screen.getByText("2026년 12월 5일")).toBeVisible();
  const sections = [["1. 서비스", "TrackSync는 노래방송 다시보기·라이브의 노래 구간을 찾아 타임스탬프 목록을 만드는 도구입니다. 결과는 자동 분석이라 틀릴 수 있어 확인 후 사용해야 합니다."], ["2. 계정", "Google 계정 또는 이메일로 가입합니다. 이메일 가입은 인증을 마쳐야 분석을 시작할 수 있습니다. 계정 정보는 본인이 관리합니다."], ["3. 이용자의 책임", "본인 또는 권리자에게 허락받은 영상·방송만 분석합니다. 다른 사람의 권리를 침해하는 이용, 서비스에 과도한 부하를 주는 이용은 금지됩니다."], ["4. 무료 제공과 유료 플랜", "지금의 기능은 무료입니다. 유료 플랜(Creator Pro·Studio)은 출시할 때 가격·조건을 따로 안내하고 동의를 받습니다."], ["5. 서비스 변경·중단", "기능은 바뀌거나 중단될 수 있으며, 중요한 변경은 미리 알립니다."], ["6. 문의", "요금제 페이지의 문의하기로 연락합니다."]];
  expect(screen.getAllByRole("heading", { level: 2 })).toHaveLength(sections.length);
  for (const [heading, text] of sections) {
    const section = screen.getByRole("heading", { level: 2, name: heading }).parentElement;
    expect(section?.tagName).toBe("SECTION");
    if (!section) throw new Error("Missing section");
    expect(within(section).getByText(text)).toBeVisible();
  }
});
