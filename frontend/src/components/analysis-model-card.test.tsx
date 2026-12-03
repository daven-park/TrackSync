import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AnalysisModelCard } from "./analysis-model-card";
import { CARD, FOCUS } from "./ui";

describe("AnalysisModelCard", () => {
  it("shows the standard model selected and Pro as coming soon", () => {
    const { container } = render(<AnalysisModelCard />);

    const card = screen.getByRole("region", { name: "분석 모델" });
    expect(card).toHaveClass(...CARD.split(" "));
    expect(within(card).getByRole("heading", { level: 2, name: "분석 모델" })).toBeInTheDocument();
    expect(within(card).getByText("요금제에 따라 곡 인식 모델이 달라져요.")).toBeInTheDocument();
    const models = within(card).getByRole("radiogroup", { name: "분석 모델 선택" });
    const standard = within(models).getByRole("radio", { name: /표준/ });
    const pro = within(models).getByRole("radio", { name: /Pro/ });
    expect(standard).toBeChecked();
    expect(standard).toBeEnabled();
    expect(pro).toBeDisabled();
    expect(pro).not.toBeChecked();
    for (const radio of [standard, pro]) {
      expect(radio).toHaveClass("accent-secondary", ...FOCUS.split(" "));
    }
    for (const text of [
      "기본 · 무료",
      "준비 중",
      "TrackSync가 학습한 기본 모델로 노래 구간을 찾아요. 곡명은 결과 화면에서 확인하고 채워요.",
      "더 정밀하게 튜닝한 곡 인식 모델로 분석해요.",
      "튜닝한 상위 곡 인식 모델",
      "제공되는 모든 기능",
      "고도화 서비스 우선 제공",
    ]) {
      expect(within(models).getByText(text)).toBeVisible();
    }
    expect(container.querySelectorAll("label p, label ul, label li")).toHaveLength(0);
  });

  it("keeps the standard model selected when Pro is clicked", () => {
    render(<AnalysisModelCard />);

    const standard = screen.getByRole("radio", { name: /표준/ });
    const pro = screen.getByRole("radio", { name: /Pro/ });
    fireEvent.click(pro);

    expect(standard).toBeChecked();
    expect(pro).not.toBeChecked();
  });
});
