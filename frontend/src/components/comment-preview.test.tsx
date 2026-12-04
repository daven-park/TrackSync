import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { CommentPreview } from "./comment-preview";
import { CARD } from "./ui";

const TEXT = "00:14:32 윤하 - 사건의 지평선\n00:28:10 NewJeans - Hype Boy";
const HINT = "유튜브 댓글에 붙여넣으면 시각이 재생 링크로 바뀌어요";
const EMPTY_HINT = "곡명이 있는 트랙을 추가하면 여기에 댓글 형식으로 보여요";

describe("CommentPreview", () => {
  it("shows the preview card with a hint and no copy button", () => {
    render(<CommentPreview text={TEXT} />);

    const card = screen.getByRole("region", { name: "유튜브 댓글 미리보기" });
    expect(card).toHaveClass(...CARD.split(" "), "flex", "flex-col", "gap-3", "p-4", "md:p-6");
    const heading = within(card).getByRole("heading", { name: "유튜브 댓글 미리보기", level: 3 });
    expect(heading).toHaveClass("flex", "items-center", "gap-2", "text-lg", "font-semibold", "text-on-surface");
    expect(heading.querySelector('svg[aria-hidden="true"]')).toHaveClass("lucide-message-square-text", "size-5", "shrink-0", "text-secondary");
    expect(heading.firstElementChild?.tagName.toLowerCase()).toBe("svg");

    const preview = within(card).getByLabelText("댓글 미리보기");
    expect(preview.tagName).toBe("PRE");
    expect(preview.textContent).toBe(TEXT);
    expect(preview).toHaveClass("overflow-x-auto", "rounded-xl", "border", "border-outline-variant", "bg-surface-container-low", "p-4", "font-mono", "text-sm", "tabular-nums", "break-words", "whitespace-pre-wrap", "text-on-surface");
    const hint = within(card).getByText(HINT).closest("p");
    expect(hint).toHaveClass("flex", "items-start", "gap-2", "text-sm", "text-on-surface-variant");
    expect(hint?.querySelector('svg[aria-hidden="true"]')).toHaveClass("lucide-lightbulb", "mt-0.5", "size-4", "shrink-0");
    expect(card.lastElementChild).toBe(hint);
    expect(within(card).queryByText(EMPTY_HINT)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "전체 복사" })).not.toBeInTheDocument();
  });

  it("shows the empty hint until there is comment text", () => {
    const { rerender } = render(<CommentPreview text="" />);
    expect(screen.getByText(EMPTY_HINT)).toHaveClass("rounded-xl", "border", "border-dashed", "border-outline-variant", "p-4", "text-on-surface-variant");
    expect(screen.queryByLabelText("댓글 미리보기")).not.toBeInTheDocument();
    expect(screen.getByText(HINT)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "전체 복사" })).not.toBeInTheDocument();

    rerender(<CommentPreview text={TEXT} />);
    expect(screen.queryByText(EMPTY_HINT)).not.toBeInTheDocument();
    expect(screen.getByLabelText("댓글 미리보기").textContent).toBe(TEXT);
  });
});
