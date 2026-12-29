import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { fetchSharedTimeline, type SharedResult, type SharedTimeline } from "@/lib/share";
import { SharedView } from "./shared-view";
import { CARD } from "./ui";

vi.mock("@/lib/share", () => ({ fetchSharedTimeline: vi.fn() }));
afterEach(() => { vi.unstubAllGlobals(); vi.clearAllMocks(); });

it("shows the shared tracks with copy and format", async () => {
  const timeline: SharedTimeline = {
    sourceTitle: "240518 노래방송", platform: "youtube", channelName: "아이네 Ch.", durationSeconds: 15158,
    tracks: [
      { kind: "chapter", startTime: 0, endTime: null, title: "오프닝", artist: null, note: null },
      { kind: "song", startTime: 872, endTime: 1094, title: "사건의 지평선", artist: "윤하", note: "레전드" },
      { kind: "song", startTime: 1690, endTime: null, title: "Sparks", artist: null, note: null },
    ],
  };
  vi.mocked(fetchSharedTimeline).mockResolvedValueOnce({ kind: "ok", timeline });
  const writeText = vi.fn().mockResolvedValue(undefined);
  vi.stubGlobal("navigator", { clipboard: { writeText } });
  const { unmount } = render(<SharedView token="abc" />);
  const summary = await screen.findByRole("region", { name: "공유된 작업" });
  expect(fetchSharedTimeline).toHaveBeenCalledWith("abc");
  expect(screen.getByText("TrackSync로 정리한 타임라인")).toBeVisible();
  expect(screen.getByRole("img", { name: "TrackSync" }).closest("a")).toHaveAttribute("href", "/");
  expect(within(summary).getByRole("heading", { name: timeline.sourceTitle ?? "" })).toBeVisible();
  expect(within(summary).getByText("아이네 Ch.")).toBeVisible();
  expect(within(summary).getByText("YouTube")).toBeVisible();
  expect(summary).toHaveTextContent("총 2곡");
  expect(summary).toHaveTextContent("영상 길이 4시간 12분");
  const list = within(screen.getByRole("region", { name: "트랙 목록" }));
  const cards = list.getAllByRole("listitem");
  expect(cards).toHaveLength(3);
  for (const card of cards) expect(card).toHaveClass(...CARD.split(" "), "p-4");
  expect(within(cards[0]).getByText("🎙️ 오프닝")).toBeVisible();
  expect(within(cards[1]).getByText("00:14:32")).toBeVisible();
  expect(within(cards[1]).getByText("사건의 지평선")).toBeVisible();
  expect(within(cards[1]).getByText("윤하")).toBeVisible();
  expect(within(cards[1]).getByText("3:42")).toBeVisible();
  expect(within(cards[1]).getByText("레전드")).toBeVisible();
  expect(list.queryAllByRole("button")).toHaveLength(0);
  expect(screen.getAllByRole("button")).toEqual([screen.getByRole("button", { name: "전체 복사" })]);
  const select = screen.getByRole("combobox", { name: "댓글 형식" });
  expect(select).toHaveValue("standard");
  const preview = screen.getByLabelText("댓글 미리보기");
  expect(preview.nextElementSibling).toContainElement(screen.getByRole("button", { name: "전체 복사" }));
  expect(preview.tagName).toBe("PRE");
  expect(preview.textContent).toBe("00:00:00 🎙️ 오프닝\n00:14:32 윤하 - 사건의 지평선 (레전드)\n00:28:10 Sparks");
  fireEvent.change(select, { target: { value: "bracket" } });
  const bracket = "[00:00:00] 🎙️ 오프닝\n[00:14:32] 윤하 - 사건의 지평선 (레전드)\n[00:28:10] Sparks";
  expect(preview.textContent).toBe(bracket);
  await act(async () => fireEvent.click(screen.getByRole("button", { name: "전체 복사" })));
  expect(writeText).toHaveBeenCalledWith(bracket);
  fireEvent.change(select, { target: { value: "invalid" } });
  expect(select).toHaveValue("bracket");
  expect(preview.textContent).toBe(bracket);
  unmount();

  vi.mocked(fetchSharedTimeline).mockResolvedValueOnce({ kind: "ok", timeline: {
    sourceTitle: null, platform: null, channelName: null, durationSeconds: null, tracks: [],
  } });
  render(<SharedView token="empty" />);
  expect(await screen.findByRole("heading", { name: "제목 없음" })).toBeVisible();
  expect(screen.getByRole("region", { name: "공유된 작업" })).toHaveTextContent("총 0곡");
  expect(screen.queryByText(/영상 길이/)).not.toBeInTheDocument();
  expect(screen.getByText("아직 정리된 트랙이 없어요")).toBeVisible();
  expect(screen.getByRole("button", { name: "전체 복사" })).toBeDisabled();
});

it("shows loading, then a missing-link notice", async () => {
  let finish: (value: SharedResult) => void = () => {};
  vi.mocked(fetchSharedTimeline).mockReturnValueOnce(new Promise((resolve) => { finish = resolve; }));
  const { unmount } = render(<SharedView token="missing" />);
  expect(screen.getByText("불러오는 중")).toBeVisible();
  await act(async () => finish({ kind: "notFound" }));
  expect(screen.getByText("공유가 끝났거나 없는 링크예요")).toBeVisible();
  expect(screen.getByRole("link", { name: "TrackSync 홈으로" })).toHaveAttribute("href", "/");
  unmount();

  vi.mocked(fetchSharedTimeline).mockResolvedValueOnce({ kind: "failed" });
  const failed = render(<SharedView token="failed" />);
  expect(await screen.findByText("타임라인을 불러오지 못했어요")).toBeVisible();
  failed.unmount();

  vi.mocked(fetchSharedTimeline).mockReturnValueOnce(new Promise((resolve) => { finish = resolve; }));
  const pending = render(<SharedView token="late" />);
  pending.unmount();
  await act(async () => finish({ kind: "notFound" }));
});
