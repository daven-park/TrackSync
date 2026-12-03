import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CommentPreview } from "./comment-preview";
import { BUTTON_PRIMARY } from "./ui";

const TEXT = "00:14:32 윤하 - 사건의 지평선\n00:28:10 NewJeans - Hype Boy";

describe("CommentPreview", () => {
  it("previews the comment text", () => {
    render(<CommentPreview text={TEXT} />);

    expect(screen.getByRole("heading", { name: "유튜브 댓글용 타임스탬프" })).toBeInTheDocument();
    expect(screen.getByText("유튜브 댓글에 붙여넣으면 시각이 재생 링크로 바뀌어요")).toBeInTheDocument();
    const preview = screen.getByLabelText("댓글 미리보기");
    expect(preview.textContent).toBe(TEXT); // the line breaks are kept
    expect(preview.tagName).toBe("PRE");
    expect(preview).toHaveClass("font-mono");
  });

  it("styles the copy button as the primary button and the preview as a bordered block", () => {
    render(<CommentPreview text={TEXT} />);

    expect(screen.getByRole("button", { name: "전체 복사" })).toHaveClass(...BUTTON_PRIMARY.split(" "));
    expect(screen.getByLabelText("댓글 미리보기")).toHaveClass(
      "rounded-xl",
      "border-outline-variant",
      "bg-surface-container-low",
      "p-4",
      "text-sm",
    );
  });

  it("shows a hint and disables copy with nothing to export", () => {
    const { rerender } = render(<CommentPreview text="" />);
    expect(screen.getByText("곡명이 있는 트랙을 추가하면 여기에 댓글 형식으로 보여요")).toBeInTheDocument();
    expect(screen.queryByLabelText("댓글 미리보기")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "전체 복사" })).toBeDisabled();

    rerender(<CommentPreview text={TEXT} />);
    expect(screen.queryByText("곡명이 있는 트랙을 추가하면 여기에 댓글 형식으로 보여요")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "전체 복사" })).toBeEnabled();
  });

  describe("copying", () => {
    afterEach(() => {
      vi.useRealTimers();
      vi.unstubAllGlobals();
    });

    function stubClipboard() {
      const writeText = vi.fn().mockResolvedValue(undefined);
      vi.stubGlobal("navigator", { clipboard: { writeText } });
      return writeText;
    }
    const copy = () => act(async () => fireEvent.click(screen.getByRole("button", { name: "전체 복사" })));
    const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

    it("copies and confirms", async () => {
      vi.useFakeTimers();
      const writeText = stubClipboard();
      const { unmount } = render(<CommentPreview text={TEXT} />);
      expect(screen.queryByRole("status")).not.toBeInTheDocument();

      await copy();
      expect(writeText).toHaveBeenCalledWith(TEXT);
      expect(screen.getByRole("status")).toHaveTextContent("클립보드에 복사했어요");

      await advance(1999);
      expect(screen.getByRole("status")).toBeInTheDocument();
      await advance(1);
      expect(screen.queryByRole("status")).not.toBeInTheDocument();

      // Copying again restarts the two seconds.
      await copy();
      await advance(1500);
      await copy();
      await advance(1500);
      expect(screen.getByRole("status")).toBeInTheDocument();

      // Leaving the page clears the timer.
      unmount();
      expect(vi.getTimerCount()).toBe(0);
    });

    it("explains a failed copy", async () => {
      vi.stubGlobal("navigator", { clipboard: { writeText: vi.fn().mockRejectedValue(new DOMException("denied", "NotAllowedError")) } });
      render(<CommentPreview text={TEXT} />);

      await copy();
      expect(screen.getByRole("alert")).toHaveTextContent("복사하지 못했어요. 텍스트를 직접 선택해 복사해 주세요");
      expect(screen.queryByRole("status")).not.toBeInTheDocument();

      // The next try starts clean: the alert goes away once the copy works.
      stubClipboard();
      await copy();
      expect(screen.queryByRole("alert")).not.toBeInTheDocument();
      expect(screen.getByRole("status")).toBeInTheDocument();
    });
  });
});
