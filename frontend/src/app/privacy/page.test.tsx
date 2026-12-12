import { render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import Page from "./page";

it("shows the draft notice, update date and contracted sections", () => {
  render(<Page />);
  expect(screen.getByRole("main")).toHaveClass("mx-auto", "max-w-3xl", "p-4", "md:p-8", "break-keep");
  const badge = screen.getByText("법률 검토 전 초안");
  expect(badge.tagName).toBe("P");
  expect(badge).toHaveClass("rounded-full", "border", "border-warning", "px-3", "py-1", "text-xs", "font-semibold", "text-warning", "w-fit");
  expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("개인정보처리방침(초안)");
  expect(screen.getByText("2026년 12월 5일")).toBeVisible();
  const sections = [["1. 모으는 정보", "이메일 주소 / 이메일 가입 시 비밀번호의 해시(원문은 저장하지 않음) / Google 로그인 시 Google 계정 식별자 / 분석한 영상의 제목·채널 이름·썸네일 주소·길이 / 트랙·감지 구간·1초 단위 음량 / 알림 기록 / 문의할 때 남긴 이름·이메일·내용"], ["2. 쓰는 목적", "로그인, 분석 결과 제공, 인증·비밀번호 재설정 메일, 문의 답변에만 씁니다."], ["3. 보관과 삭제", "올린 영상·오디오는 분석이 끝나면 지웁니다. 계정 정보와 분석 결과는 계정이 있는 동안 보관합니다(계정 삭제 기능은 준비 중이며, 그 전에는 문의로 삭제를 요청할 수 있습니다)."], ["4. 제3자 제공", "법령에 따른 경우를 빼고 제3자에게 제공하지 않습니다. 메일 발송을 위해 운영자가 설정한 메일 서버를 거칩니다."], ["5. 문의", "요금제 페이지의 문의하기로 연락합니다."]];
  expect(screen.getAllByRole("heading", { level: 2 })).toHaveLength(sections.length);
  for (const [heading, text] of sections) {
    const section = screen.getByRole("heading", { level: 2, name: heading }).parentElement;
    expect(section?.tagName).toBe("SECTION");
    if (!section) throw new Error("Missing section");
    if (heading === "1. 모으는 정보") {
      const items = within(section).getAllByRole("listitem");
      expect(items.map((item) => item.textContent)).toEqual(text.split(" / "));
    } else {
      expect(within(section).getByText(text)).toBeVisible();
    }
  }
});
