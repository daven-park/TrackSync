import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { JobStatus } from "@/lib/job-status";
import { ResultHeader } from "./result-header";

describe("ResultHeader", () => {
  it("shows title, platform, and length", () => {
    const { rerender } = render(<ResultHeader title="240518 노래방송 다시보기" platform="youtube" durationSeconds={15158} status="done" />);
    expect(screen.getByRole("heading", { level: 1, name: "240518 노래방송 다시보기" })).toBeInTheDocument();
    expect(screen.getByText("YouTube")).toBeInTheDocument();
    expect(screen.getByText("4시간 12분")).toBeInTheDocument();

    rerender(<ResultHeader title={null} platform="upload" durationSeconds={2700} status="done" />);
    expect(screen.getByRole("heading", { level: 1, name: "제목 없음" })).toBeInTheDocument();
    expect(screen.getByText("파일")).toBeInTheDocument();
    expect(screen.getByText("45분")).toBeInTheDocument();

    rerender(<ResultHeader title="x" platform={null} durationSeconds={null} status="done" />);
    expect(screen.queryByText("YouTube")).not.toBeInTheDocument();
    expect(screen.queryByText("파일")).not.toBeInTheDocument();
    expect(screen.queryByText(/분$/)).not.toBeInTheDocument();
  });

  it("shows the shared status word for every status", () => {
    const words: [JobStatus, string, string][] = [
      ["queued", "대기 중", "text-on-surface-variant"],
      ["downloading", "다운로드 중", "text-primary"],
      ["extracting_audio", "오디오 추출 중", "text-primary"],
      ["segmenting", "분석 중", "text-primary"],
      ["done", "완료", "text-tertiary"],
      ["partial", "부분 완료", "text-secondary"],
      ["failed", "실패", "text-error"],
    ];
    const { rerender } = render(<ResultHeader title="x" platform={null} durationSeconds={null} status="queued" />);

    for (const [status, word, className] of words) {
      rerender(<ResultHeader title="x" platform={null} durationSeconds={null} status={status} />);
      expect(screen.getByText(word)).toHaveClass(className);
    }
  });
});
