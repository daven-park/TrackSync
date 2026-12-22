import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { JobStatus } from "@/lib/job-status";
import { ResultHeader } from "./result-header";
import { BUTTON_OUTLINE_SM, CARD } from "./ui";

describe("ResultHeader", () => {
  it("keeps the thumbnail wrapper as wide as the thumbnail", () => {
    render(<ResultHeader title="노래 방송" platform="youtube" thumbnailUrl="https://example.test/image.jpg" channelName="채널" durationSeconds={3725} status="done" finishedAt={null} trackCount={3} untitledCount={0} singingSeconds={300} commentText="타임스탬프" />);

    const thumbnail = screen.getByRole("img", { name: "영상 썸네일" });
    expect(thumbnail.parentElement).toHaveClass("self-start");
    expect(screen.getByText("01:02:05").parentElement).toBe(thumbnail.parentElement);
  });

  it("shows a large thumbnail with a duration badge and icon stats", () => {
    const finishedAt = new Date(2026, 9, 10, 12, 5).toISOString();
    const { rerender } = render(<ResultHeader title="노래 방송" platform="youtube" thumbnailUrl="https://example.test/image.jpg" channelName="채널" durationSeconds={3725} status="done" finishedAt={finishedAt} trackCount={3} untitledCount={1} singingSeconds={300} commentText="타임스탬프" />);
    const card = screen.getByRole("region", { name: "작업 요약" });
    expect(card).toHaveClass("md:items-center");
    const image = screen.getByRole("img", { name: "영상 썸네일" });
    expect(image).toHaveAttribute("width", "160");
    expect(image).toHaveAttribute("height", "90");
    expect(image).toHaveStyle({ width: "160px", height: "90px" });
    expect(image.parentElement).toHaveClass("relative", "shrink-0");
    const badge = screen.getByText("01:02:05");
    expect(badge.parentElement).toBe(image.parentElement);
    expect(badge).toHaveClass("absolute", "right-1", "bottom-1", "rounded", "px-1", "font-mono", "text-xs", "tabular-nums", "bg-surface-container-lowest/90", "text-on-surface");
    const title = screen.getByRole("heading", { name: "노래 방송" });
    expect(title).not.toHaveClass("line-clamp-2");
    const meta = title.previousElementSibling;
    for (const text of ["YouTube", "채널", "완료", "분석 완료 2026.10.10 12:05"]) {
      expect(meta).toContainElement(screen.getByText(text));
    }
    const stats = title.nextElementSibling;
    for (const text of ["총 3곡", "총 가창시간 5분", "영상 길이 1시간 2분"]) {
      const label = screen.getByText(text);
      expect(label.parentElement).toBe(stats);
      expect(label).toHaveClass("inline-flex", "items-center", "gap-1.5");
      expect(label.querySelector('svg[aria-hidden="true"]')).toHaveClass("size-4", "shrink-0");
    }
    expect(stats).toContainElement(screen.getByText("곡명 미확인 1개"));
    const copy = screen.getByRole("button", { name: "타임스탬프 복사" });
    expect(copy.querySelector('svg[aria-hidden="true"]')).toHaveClass("size-4", "shrink-0");
    expect(copy.parentElement?.parentElement?.parentElement).toBe(card);
    rerender(<ResultHeader title="노래 방송" platform="youtube" thumbnailUrl="https://example.test/image.jpg" channelName="채널" durationSeconds={65} status="done" finishedAt={finishedAt} trackCount={3} untitledCount={1} singingSeconds={300} commentText="타임스탬프" />);
    expect(screen.getByText("01:05")).toBeVisible();
  });

  it("hides the thumbnail, badge and video length when unknown", () => {
    render(<ResultHeader title="x" platform={null} thumbnailUrl={null} channelName={null} durationSeconds={null} status="done" finishedAt={null} trackCount={0} untitledCount={0} singingSeconds={0} commentText="" />);
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(screen.queryByText(/영상 길이/)).not.toBeInTheDocument();
    expect(screen.getByRole("region", { name: "작업 요약" }).querySelector(".absolute")).not.toBeInTheDocument();
  });

  afterEach(() => vi.unstubAllGlobals());

  it("shows title, platform, and length", () => {
    const { rerender } = render(<ResultHeader title="240518 노래방송 다시보기" platform="youtube" thumbnailUrl={null} channelName={null} durationSeconds={15158} status="done" finishedAt={null} trackCount={0} untitledCount={0} singingSeconds={0} commentText="" />);
    expect(screen.getByRole("heading", { level: 1, name: "240518 노래방송 다시보기" })).toBeInTheDocument();
    expect(screen.getByText("YouTube")).toBeInTheDocument();
    expect(screen.getByText("영상 길이 4시간 12분")).toBeInTheDocument();

    rerender(<ResultHeader title={null} platform="upload" thumbnailUrl={null} channelName={null} durationSeconds={2700} status="done" finishedAt={null} trackCount={0} untitledCount={0} singingSeconds={0} commentText="" />);
    expect(screen.getByRole("heading", { level: 1, name: "제목 없음" })).toBeInTheDocument();
    expect(screen.getByText("파일")).toBeInTheDocument();
    expect(screen.getByText("영상 길이 45분")).toBeInTheDocument();

    rerender(<ResultHeader title="x" platform={null} thumbnailUrl={null} channelName={null} durationSeconds={null} status="done" finishedAt={null} trackCount={0} untitledCount={0} singingSeconds={0} commentText="" />);
    expect(screen.queryByText("YouTube")).not.toBeInTheDocument();
    expect(screen.queryByText("파일")).not.toBeInTheDocument();
    expect(screen.queryByText(/분$/)).not.toBeInTheDocument();
  });

  it("shows the whole title, wrapping one without spaces", () => {
    const title = "가".repeat(120);
    render(
      <ResultHeader
        title={title}
        platform={null}
        thumbnailUrl={null}
        channelName={null}
        durationSeconds={null}
        status="done"
        finishedAt={null}
        trackCount={0}
        untitledCount={0}
        singingSeconds={0}
        commentText=""
      />,
    );

    const heading = screen.getByRole("heading", { level: 1, name: title });
    expect(heading).not.toHaveClass("line-clamp-2");
    expect(heading).toHaveClass("[overflow-wrap:anywhere]");
    expect(heading.textContent).toBe(title);
  });

  it("styles the copy button as a small outline button inside a card", () => {
    render(<ResultHeader title="x" platform="youtube" thumbnailUrl={null} channelName={null} durationSeconds={15158} status="done" finishedAt={null} trackCount={4} untitledCount={0} singingSeconds={0} commentText="00:14 a - b" />);

    expect(screen.getByRole("button", { name: "타임스탬프 복사" })).toHaveClass(...BUTTON_OUTLINE_SM.split(" "));
    expect(screen.getByRole("button", { name: "타임스탬프 복사" })).not.toHaveClass("text-primary");
    expect(screen.getByRole("region", { name: "작업 요약" })).toHaveClass(...CARD.split(" "), "p-4", "md:p-6");
    expect(screen.getByRole("heading", { level: 1 })).toHaveClass("tracking-tight");
  });

  it("uses the body font for the meta line", () => {
    const finishedAt = new Date(2026, 9, 11, 11, 35).toISOString();
    render(
      <ResultHeader title="x" platform="youtube" thumbnailUrl={null} channelName={null} durationSeconds={15158} status="done" finishedAt={finishedAt} trackCount={4} untitledCount={0} singingSeconds={540} commentText="" />,
    );

    // The Korean labels look spaced out in the monospace font; digits stay aligned with tabular-nums instead.
    const meta = screen.getByText("총 4곡").parentElement;
    expect(meta).toHaveClass("tabular-nums");
    for (const text of ["YouTube", "완료", "영상 길이 4시간 12분", "총 4곡", "총 가창시간 9분", "분석 완료 2026.10.11 11:35"]) {
      expect(screen.getByText(text)).not.toHaveClass("font-mono");
    }
    expect(meta).not.toHaveClass("font-mono");
  });

  it("counts untitled tracks as 곡명 미확인", () => {
    const props = {
      title: "x",
      platform: null,
      thumbnailUrl: null,
      channelName: null,
      durationSeconds: null,
      status: "done",
      finishedAt: null,
      trackCount: 4,
      singingSeconds: 0,
      commentText: "",
    } as const;
    const { rerender } = render(<ResultHeader {...props} untitledCount={0} />);
    expect(screen.queryByText(/곡명 미확인/)).not.toBeInTheDocument();

    rerender(<ResultHeader {...props} untitledCount={2} />);
    const count = screen.getByText("곡명 미확인 2개");
    // Part of the meta line, after the track total, in its muted body-font style.
    expect(count.parentElement).toHaveClass("tabular-nums");
    expect(count).toHaveClass("text-on-surface-variant");
    expect(count).not.toHaveClass("font-mono");
    expect(screen.getByText("총 4곡").compareDocumentPosition(count) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    rerender(<ResultHeader {...props} untitledCount={1} />);
    expect(screen.getByText("곡명 미확인 1개")).toBeInTheDocument();
  });

  it("shows the shared status word, colored by its role, for every status", () => {
    const words: [JobStatus, string, string][] = [
      ["queued", "대기 중", "text-on-surface-variant"],
      ["downloading", "다운로드 중", "text-secondary"],
      ["extracting_audio", "오디오 추출 중", "text-secondary"],
      ["segmenting", "분석 중", "text-secondary"],
      ["done", "완료", "text-tertiary"],
      ["partial", "부분 완료", "text-warning"],
      ["failed", "실패", "text-error"],
    ];
    const { rerender } = render(<ResultHeader title="x" platform={null} thumbnailUrl={null} channelName={null} durationSeconds={null} status="queued" finishedAt={null} trackCount={0} untitledCount={0} singingSeconds={0} commentText="" />);

    for (const [status, word, className] of words) {
      rerender(<ResultHeader title="x" platform={null} thumbnailUrl={null} channelName={null} durationSeconds={null} status={status} finishedAt={null} trackCount={0} untitledCount={0} singingSeconds={0} commentText="" />);
      expect(screen.getByText(word)).toHaveClass(className);
    }
  });

  it("shows when analysis finished", () => {
    const finishedAt = new Date(2026, 9, 10, 12, 5).toISOString();
    const { rerender } = render(
      <ResultHeader title="x" platform={null} thumbnailUrl={null} channelName={null} durationSeconds={null} status="done" finishedAt={finishedAt} trackCount={0} untitledCount={0} singingSeconds={0} commentText="" />,
    );
    expect(screen.getByText("분석 완료 2026.10.10 12:05")).toBeInTheDocument();

    rerender(<ResultHeader title="x" platform={null} thumbnailUrl={null} channelName={null} durationSeconds={null} status="segmenting" finishedAt={null} trackCount={0} untitledCount={0} singingSeconds={0} commentText="" />);
    expect(screen.queryByText(/분석 완료/)).not.toBeInTheDocument();
  });

  it("shows track count and singing time", () => {
    const { rerender } = render(
      <ResultHeader title="x" platform={null} thumbnailUrl={null} channelName={null} durationSeconds={null} status="done" finishedAt={null} trackCount={3} untitledCount={0} singingSeconds={6480} commentText="" />,
    );
    expect(screen.getByText("총 3곡")).toBeInTheDocument();
    expect(screen.getByText("총 가창시간 1시간 48분")).toBeInTheDocument();

    rerender(<ResultHeader title="x" platform={null} thumbnailUrl={null} channelName={null} durationSeconds={null} status="done" finishedAt={null} trackCount={1} untitledCount={0} singingSeconds={300} commentText="" />);
    expect(screen.getByText("총 1곡")).toBeInTheDocument();
    expect(screen.getByText("총 가창시간 5분")).toBeInTheDocument();

    // No track has an end time: there is no singing time to total.
    rerender(<ResultHeader title="x" platform={null} thumbnailUrl={null} channelName={null} durationSeconds={null} status="done" finishedAt={null} trackCount={2} untitledCount={0} singingSeconds={0} commentText="" />);
    expect(screen.getByText("총 2곡")).toBeInTheDocument();
    expect(screen.queryByText(/총 가창시간/)).not.toBeInTheDocument();
  });

  it("copies timestamps from the header", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    const text = "00:14:32 윤하 - 사건의 지평선\n00:28:10 NewJeans - Hype Boy";
    render(<ResultHeader title="x" platform={null} thumbnailUrl={null} channelName={null} durationSeconds={null} status="done" finishedAt={null} trackCount={2} untitledCount={0} singingSeconds={0} commentText={text} />);

    await act(async () => fireEvent.click(screen.getByRole("button", { name: "타임스탬프 복사" })));
    expect(writeText).toHaveBeenCalledWith(text);
    expect(screen.getByRole("status")).toHaveTextContent("클립보드에 복사했어요");
  });

  it("shows a thumbnail and channel name near the title", () => {
    render(
      <ResultHeader
        title="x"
        platform={null}
        thumbnailUrl="https://i.ytimg.com/vi/abc/hqdefault.jpg"
        channelName="모던 아이돌 채널"
        durationSeconds={null}
        status="done"
        finishedAt={null}
        trackCount={0}
        untitledCount={0}
        singingSeconds={0}
        commentText=""
      />,
    );
    expect(screen.getByRole("img")).toHaveAttribute("src", "https://i.ytimg.com/vi/abc/hqdefault.jpg");
    expect(screen.getByText("모던 아이돌 채널")).toBeInTheDocument();
  });

  it("hides the thumbnail and channel name when absent", () => {
    render(
      <ResultHeader
        title="x"
        platform={null}
        thumbnailUrl={null}
        channelName={null}
        durationSeconds={null}
        status="done"
        finishedAt={null}
        trackCount={0}
        untitledCount={0}
        singingSeconds={0}
        commentText=""
      />,
    );
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(screen.queryByText("모던 아이돌 채널")).not.toBeInTheDocument();
  });

  it("hides the thumbnail for a non-https url", () => {
    render(
      <ResultHeader
        title="x"
        platform={null}
        thumbnailUrl="http://i.ytimg.com/vi/abc/hqdefault.jpg"
        channelName="모던 아이돌 채널"
        durationSeconds={null}
        status="done"
        finishedAt={null}
        trackCount={0}
        untitledCount={0}
        singingSeconds={0}
        commentText=""
      />,
    );
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(screen.getByText("모던 아이돌 채널")).toBeInTheDocument();
  });

  it("disables the header copy with nothing to export", () => {
    const { rerender } = render(<ResultHeader title="x" platform={null} thumbnailUrl={null} channelName={null} durationSeconds={null} status="done" finishedAt={null} trackCount={0} untitledCount={0} singingSeconds={0} commentText="" />);
    expect(screen.getByRole("button", { name: "타임스탬프 복사" })).toBeDisabled();

    rerender(<ResultHeader title="x" platform={null} thumbnailUrl={null} channelName={null} durationSeconds={null} status="done" finishedAt={null} trackCount={1} untitledCount={0} singingSeconds={0} commentText="00:14:32 윤하 - 사건의 지평선" />);
    expect(screen.getByRole("button", { name: "타임스탬프 복사" })).toBeEnabled();
  });
});
