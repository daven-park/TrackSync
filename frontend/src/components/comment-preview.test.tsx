import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { CommentPreview } from "./comment-preview";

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
});
