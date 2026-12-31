import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { ExportInput } from "@/lib/export";
import { CopyCard } from "./copy-card";
import { BUTTON_OUTLINE_SM, BUTTON_PRIMARY_LG, CARD } from "./ui";

vi.mock("./share-card", () => ({ ShareCard: () => <button>공유하기</button> }));

it("gathers the copy, download and add actions", () => {
  const input: ExportInput = { tracks: [], durationSeconds: null, sourceTitle: null };
  const onAddTrack = vi.fn();
  const { rerender } = render(<CopyCard jobId={7} text="00:14:32 윤하 - 사건의 지평선" input={input} onAddTrack={onAddTrack} format="standard" onFormatChange={vi.fn()} includeSuggestions onIncludeSuggestionsChange={vi.fn()} />);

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
  expect(add.parentElement).toHaveClass("grid", "grid-cols-3", "gap-2");
  expect(add).toHaveClass("col-span-full");
  for (const name of ["TXT 받기", "CSV 받기"]) {
    expect(within(card).getByRole("button", { name })).toBeVisible();
  }
  expect(add.previousElementSibling).toBe(within(card).getByRole("button", { name: "공유하기" }));
  fireEvent.click(add);
  expect(onAddTrack).toHaveBeenCalledTimes(1);
  rerender(<CopyCard jobId={7} text="" input={input} onAddTrack={onAddTrack} format="standard" onFormatChange={vi.fn()} includeSuggestions onIncludeSuggestionsChange={vi.fn()} />);
  expect(copy).toBeDisabled();
});

it("offers the comment formats", () => {
  const onFormatChange = vi.fn();
  render(<CopyCard jobId={7} text="" input={{ tracks: [], durationSeconds: null, sourceTitle: null }} onAddTrack={vi.fn()} format="standard" onFormatChange={onFormatChange} includeSuggestions onIncludeSuggestionsChange={vi.fn()} />);

  const select = screen.getByRole("combobox", { name: "댓글 형식" });
  expect(select).toHaveValue("standard");
  expect(within(select).getAllByRole("option").map((option) => [option.getAttribute("value"), option.textContent])).toEqual([
    ["standard", "00:00 가수 - 제목"],
    ["bracket", "[00:00] 가수 - 제목"],
    ["title-first", "00:00 제목 / 가수"],
    ["markdown", "Markdown 목록"],
  ]);
  const heading = screen.getByRole("heading", { name: "유튜브 댓글용 타임스탬프" });
  expect(heading.parentElement).toBe(select.parentElement);
  expect(heading.parentElement).toHaveClass("flex", "flex-wrap", "items-center", "justify-between", "gap-2");
  expect(select).toHaveClass("h-9", "rounded-lg", "border", "border-outline-variant", "bg-surface-container-lowest", "px-2", "text-sm", "text-on-surface");

  fireEvent.change(select, { target: { value: "title-first" } });
  expect(onFormatChange).toHaveBeenCalledWith("title-first");
  onFormatChange.mockClear();
  fireEvent.change(select, { target: { value: "unknown" } });
  expect(onFormatChange).not.toHaveBeenCalled();
});

it("toggles the suggested songs", () => {
  const input: ExportInput = { tracks: [], durationSeconds: null, sourceTitle: null };
  const onIncludeSuggestionsChange = vi.fn();
  const props = { jobId: 7, text: "", input, onAddTrack: vi.fn(), format: "standard", onFormatChange: vi.fn(), onIncludeSuggestionsChange } satisfies Omit<Parameters<typeof CopyCard>[0], "includeSuggestions">;
  const { rerender } = render(<CopyCard {...props} includeSuggestions />);

  const checkbox = screen.getByRole("checkbox", { name: "추천 곡 포함" });
  expect(checkbox).toBeChecked();
  expect(checkbox).toHaveClass("accent-secondary");
  fireEvent.click(checkbox);
  expect(onIncludeSuggestionsChange).toHaveBeenCalledExactlyOnceWith(false);

  rerender(<CopyCard {...props} includeSuggestions={false} />);
  expect(checkbox).not.toBeChecked();
});
