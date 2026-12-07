import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { PricingFaq } from "./pricing-faq";
import { CARD, FOCUS } from "./ui";

it("starts with four collapsed questions and reveals each contracted answer on click", () => {
  render(<PricingFaq />);
  const section = screen.getByRole("region", { name: "자주 묻는 질문" });
  expect(section).toHaveClass("flex", "flex-col", "gap-4");
  expect(within(section).getByRole("heading", { level: 2, name: "자주 묻는 질문" })).toBeVisible();
  const expected = [
    [
        "긴 방송(4시간 이상)도 분석되나요?",
        "네. YouTube 링크나 500MB 이하 파일이면 길이와 상관없이 10분 단위로 나눠 분석하고 하나의 타임라인으로 합쳐요. 걸리는 시간은 방송 길이에 따라 달라져요."
    ],
    [
        "토크나 잡담이 길게 섞여 있어도 곡을 찾나요?",
        "구간 분류 모델이 노래·허밍·대화·BGM 구간을 나눠 노래 구간만 트랙 후보로 만들어요. 곡명은 결과 화면에서 확인하고 채우면 돼요."
    ],
    [
        "결제는 언제부터 하나요?",
        "아직 결제를 받지 않아요. Creator Pro는 튜닝한 곡 인식 모델이 준비되면 출시하고, 그 전까지 지금의 모든 기능은 무료예요."
    ],
    [
        "올린 영상의 원본 오디오를 보관하나요?",
        "아니요. 분석이 끝나면 원본 오디오를 지우고, 결과 화면 파형을 그리기 위한 1초 단위 음량 숫자만 남겨요."
    ]
];
  expect(section.querySelectorAll("summary")).toHaveLength(4);
  expect(section.querySelectorAll("details")).toHaveLength(4);
  for (const [question, answer] of expected) {
    const summary = within(section).getByText(question, { exact: true });
    expect(summary.tagName).toBe("SUMMARY");
    expect(summary).toHaveClass("cursor-pointer", "font-semibold", "text-on-surface", "rounded-sm", ...FOCUS.split(" "));
    const details = summary.parentElement;
    expect(details?.tagName).toBe("DETAILS");
    expect(details).not.toHaveAttribute("open");
    expect(details).toHaveClass(...CARD.split(" "), "p-4");
    const content = within(section).getByText(answer, { exact: true });
    expect(content).not.toBeVisible();
    fireEvent.click(summary);
    expect(details).toHaveAttribute("open");
    expect(content).toBeVisible();
    fireEvent.click(summary);
    expect(content).not.toBeVisible();
  }
});

it("shows three trust notes with their policy text and decorative icons", () => {
  render(<PricingFaq />);
  const section = screen.getByRole("region", { name: "자주 묻는 질문" });
  const cards = within(section).getAllByRole("article");
  expect(cards).toHaveLength(3);
  expect(cards[0].parentElement).toHaveClass("grid", "gap-4", "md:grid-cols-3");
  const expected = [
    [
        "lucide-trash-2",
        "원본 오디오는 분석 뒤 삭제",
        "타임라인과 1초 단위 음량만 남기고 오디오 파일은 지워요."
    ],
    [
        "lucide-credit-card",
        "결제 정보를 받지 않아요",
        "Pro 출시 전에는 카드 정보를 입력할 곳이 없어요."
    ],
    [
        "lucide-gift",
        "출시 전까지 모든 기능 무료",
        "지금 있는 기능은 모두 Free 플랜에서 쓸 수 있어요."
    ]
];
  cards.forEach((card, index) => {
    const [icon, title, description] = expected[index];
    expect(card).toHaveClass(...CARD.split(" "), "p-5");
    expect(within(card).getByRole("heading", { level: 3, name: title })).toBeVisible();
    expect(within(card).getByText(description, { exact: true })).toBeVisible();
    expect(card.firstElementChild).toHaveClass(icon, "size-5", "text-secondary");
    expect(card.firstElementChild).toHaveAttribute("aria-hidden", "true");
  });
});
