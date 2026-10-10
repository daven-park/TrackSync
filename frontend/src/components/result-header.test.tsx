import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ResultHeader } from "./result-header";

describe("ResultHeader", () => {
  it("shows title, platform, and length", () => {
    const { rerender } = render(<ResultHeader title="240518 노래방송 다시보기" platform="youtube" durationSeconds={15158} />);
    expect(screen.getByRole("heading", { level: 1, name: "240518 노래방송 다시보기" })).toBeInTheDocument();
    expect(screen.getByText("YouTube")).toBeInTheDocument();
    expect(screen.getByText("4시간 12분")).toBeInTheDocument();

    rerender(<ResultHeader title={null} platform="upload" durationSeconds={2700} />);
    expect(screen.getByRole("heading", { level: 1, name: "제목 없음" })).toBeInTheDocument();
    expect(screen.getByText("파일")).toBeInTheDocument();
    expect(screen.getByText("45분")).toBeInTheDocument();

    rerender(<ResultHeader title="x" platform={null} durationSeconds={null} />);
    expect(screen.queryByText("YouTube")).not.toBeInTheDocument();
    expect(screen.queryByText("파일")).not.toBeInTheDocument();
    expect(screen.queryByText(/분$/)).not.toBeInTheDocument();
  });
});
