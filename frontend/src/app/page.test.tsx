import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

import Home from "./page";

describe("Home", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("shows the intro, the submit panel and the recent jobs without a song table", () => {
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(new Promise(() => {}))); // the job list never answers
    render(<Home />);

    expect(
      screen.getByRole("heading", { level: 1, name: "유튜브 라이브 다시보기에서 부른 곡의 타임라인을 자동으로 정리하세요" }),
    ).toBeInTheDocument();
    expect(screen.getByText("타임라인")).toHaveClass("text-secondary");
    expect(
      screen.getByText(
        "링크를 붙여넣거나 파일을 올리면 노래 구간을 찾아 유튜브 댓글·챕터에 바로 붙여넣을 수 있는 타임스탬프 목록을 만들어요.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByRole("tablist")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "최근 작업" })).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    expect(screen.queryByText("Song Catalog")).not.toBeInTheDocument();
  });

  it("puts the submit panel and the model card side by side on wide screens", () => {
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(new Promise(() => {}))); // the job list never answers
    render(<Home />);

    expect(screen.getByRole("main")).toHaveClass("max-w-6xl");
    const submit = screen.getByRole("tablist").closest("section");
    const model = screen.getByRole("region", { name: "분석 모델" });
    expect(submit).not.toBeNull();
    expect(submit?.parentElement).toBe(model.parentElement);
    expect(model.parentElement).toHaveClass("grid", "grid-cols-1", "lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]");
  });
});
