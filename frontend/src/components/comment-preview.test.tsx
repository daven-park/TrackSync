import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { CommentPreview } from "./comment-preview";

it("shows only the formatted text and no empty card or hint", () => {
  const { container, rerender } = render(<CommentPreview text="" />);
  expect(container).toBeEmptyDOMElement();
  const text = "00:14:32 윤하 - 사건의 지평선\n00:28:10 NewJeans - Hype Boy";
  rerender(<CommentPreview text={text} />);
  const preview = screen.getByLabelText("댓글 미리보기");
  expect(preview.tagName).toBe("PRE");
  expect(preview).toHaveClass("whitespace-pre-wrap");
  expect(container.textContent).toBe(text);
});
