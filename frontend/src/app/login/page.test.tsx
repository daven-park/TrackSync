import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import LoginPage from "./page";

describe("LoginPage", () => {
  it("shows the intro panel and Google sign-in link when signed out", () => {
    render(<LoginPage />);

    expect(screen.getByAltText("TrackSync")).toHaveClass("ring-outline");
    expect(
      screen.getByRole("heading", {
        level: 1,
        name: "노래방송 다시보기 타임스탬프, 직접 받아 적지 마세요",
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "영상 링크나 파일을 올리면 노래 구간을 찾고, 유튜브 댓글에 바로 붙여넣을 수 있는 타임스탬프 목록을 만들어요.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "TrackSync 시작하기" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Google 계정으로 계속하기" })).toHaveAttribute(
      "href",
      "http://localhost:8000/auth/google/login",
    );
    expect(
      screen.getByText("Google 계정으로만 로그인할 수 있어요. 비밀번호는 저장하지 않아요."),
    ).toBeInTheDocument();
  });
});
