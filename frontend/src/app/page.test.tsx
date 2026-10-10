import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

import Home from "./page";

describe("Home", () => {
  it("shows the intro and the submit panel without a song table", () => {
    render(<Home />);

    expect(
      screen.getByRole("heading", { level: 1, name: "노래방송 다시보기의 셋리스트를 타임스탬프로" }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "링크를 붙여넣거나 파일을 올리면 노래 구간을 찾아 유튜브 댓글용 타임스탬프 목록을 만들어요.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByRole("tablist")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    expect(screen.queryByText("Song Catalog")).not.toBeInTheDocument();
  });
});
