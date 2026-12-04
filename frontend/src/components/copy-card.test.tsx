import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { ExportInput } from "@/lib/export";
import { CopyCard } from "./copy-card";
import { BUTTON_OUTLINE_SM, BUTTON_PRIMARY_LG, CARD } from "./ui";

it("gathers the copy, download and add actions", () => {
  const input: ExportInput = { tracks: [], durationSeconds: null, sourceTitle: null };
  const onAddTrack = vi.fn();
  const { rerender } = render(<CopyCard text="00:14:32 윤하 - 사건의 지평선" input={input} onAddTrack={onAddTrack} />);

  const card = screen.getByRole("region", { name: "유튜브 댓글용 타임스탬프" });
  expect(card).toHaveClass(...CARD.split(" "), "flex", "flex-col", "gap-4", "p-4", "md:p-6");
  const heading = within(card).getByRole("heading", { level: 2, name: "유튜브 댓글용 타임스탬프" });
  expect(heading).toHaveClass("flex", "items-center", "gap-2");
  expect(heading.firstElementChild).toHaveAttribute("aria-hidden", "true");
  expect(heading.firstElementChild).toHaveClass("size-2", "shrink-0", "rounded-full", "bg-secondary");
  expect(within(card).queryByText("유튜브 댓글에 붙여넣으면 시각이 재생 링크로 바뀌어요")).not.toBeInTheDocument();
  const copy = within(card).getByRole("button", { name: "전체 복사" });
  expect(copy).toHaveClass(...BUTTON_PRIMARY_LG.split(" "));
  expect(copy).toBeEnabled();
  expect(copy.querySelector('svg[aria-hidden="true"]')).toHaveClass("size-4", "shrink-0");
  const add = within(card).getByRole("button", { name: "직접 곡 추가" });
  expect(add).toHaveAttribute("type", "button");
  expect(add).toHaveClass(...BUTTON_OUTLINE_SM.split(" "));
  expect(add.querySelector('svg[aria-hidden="true"]')).toHaveClass("size-4", "shrink-0");
  expect(add.parentElement).toHaveClass("flex", "flex-wrap", "gap-2");
  for (const name of ["TXT 받기", "CSV 받기"]) {
    expect(within(card).getByRole("button", { name })).toBeVisible();
  }
  fireEvent.click(add);
  expect(onAddTrack).toHaveBeenCalledTimes(1);
  rerender(<CopyCard text="" input={input} onAddTrack={onAddTrack} />);
  expect(copy).toBeDisabled();
});
