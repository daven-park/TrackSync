import { act, fireEvent, render, screen, within } from "@testing-library/react";
import type { AnchorHTMLAttributes } from "react";
import { afterEach, expect, it, vi } from "vitest";
import { fetchMonitors, type Monitor } from "@/lib/monitors";
import { formatDateTime } from "@/lib/format";
import { MonitorBoard } from "./monitor-board";
import { BUTTON_OUTLINE_SM, CARD, LINK } from "./ui";

vi.mock("@/lib/monitors", async (importOriginal) => ({ ...await importOriginal<typeof import("@/lib/monitors")>(), fetchMonitors: vi.fn() }));
vi.mock("next/link", () => ({ default: (props: AnchorHTMLAttributes<HTMLAnchorElement>) => <a {...props} /> }));
vi.mock("./monitor-start-form", () => ({ MonitorStartForm: ({ onStarted }: { onStarted: () => void }) => <button onClick={onStarted}>시작 폼</button> }));
vi.mock("./live-monitor-card", () => ({ LiveMonitorCard: ({ monitor, onStopped }: { monitor: Monitor; onStopped: () => void }) => <button onClick={onStopped}>녹화 카드 {monitor.jobId}</button> }));
afterEach(() => { vi.useRealTimers(); vi.clearAllMocks(); });

const monitor: Monitor = {
  jobId: 41, url: "https://www.youtube.com/watch?v=liveStream1", title: "노래방송", channelName: "Ine",
  thumbnailUrl: null, status: "recording", startedAt: "2026-12-05T12:00:00Z", endedAt: null,
  stopReason: null, detectedSegments: 2, lastDetectedSeconds: null, maxSeconds: 28800,
};

it("shows loading, signed-out and failure messages and the empty start view", async () => {
  let finish: (result: Awaited<ReturnType<typeof fetchMonitors>>) => void = () => {};
  vi.mocked(fetchMonitors).mockReturnValueOnce(new Promise((resolve) => { finish = resolve; }));
  const view = render(<MonitorBoard />);
  expect(screen.getByText("모니터를 불러오는 중")).toHaveClass("text-sm", "text-on-surface-variant");
  await act(async () => finish({ kind: "signedOut" }));
  expect(screen.getByText("로그인하면 라이브를 모니터할 수 있어요")).toBeVisible();
  expect(screen.getByRole("link", { name: "로그인" })).toHaveAttribute("href", "/login");
  expect(screen.getByRole("link", { name: "로그인" })).toHaveClass(...LINK.split(" "));
  view.unmount();
  vi.mocked(fetchMonitors).mockResolvedValueOnce({ kind: "failed" });
  const failed = render(<MonitorBoard />);
  expect(await screen.findByRole("alert")).toHaveTextContent("모니터를 불러오지 못했어요");
  expect(screen.getByRole("alert")).toHaveClass("text-error");
  failed.unmount();
  vi.mocked(fetchMonitors).mockResolvedValueOnce({ kind: "ok", items: [] });
  render(<MonitorBoard />);
  expect(await screen.findByRole("button", { name: "시작 폼" })).toBeVisible();
  const past = screen.getByRole("region", { name: "지난 모니터" });
  expect(past).toHaveClass("flex", "flex-col", "gap-3");
  expect(within(past).getByRole("heading", { name: "지난 모니터" })).toHaveClass("text-lg", "font-semibold");
  expect(screen.getByText("아직 모니터한 방송이 없어요")).toHaveClass("text-sm", "text-on-surface-variant");
  expect(screen.queryByRole("list")).not.toBeInTheDocument();
});

it("shows past reasons and results, reloads after actions and polls only while recording", async () => {
  vi.useFakeTimers();
  const reasons: NonNullable<Monitor["stopReason"]>[] = ["ended", "stopped", "limit", "interrupted"];
  const history: Monitor[] = reasons.map((stopReason, index) => ({ ...monitor, jobId: index + 1, status: "done", stopReason, title: `지난 방송 ${index}` }));
  history.push({ ...monitor, jobId: 5, status: "failed", title: null }, { ...monitor, jobId: 6, status: "queued" });
  vi.mocked(fetchMonitors).mockResolvedValueOnce({ kind: "ok", items: [monitor, ...history] });
  const view = render(<MonitorBoard />);
  await act(async () => {});
  expect(screen.getByRole("button", { name: "녹화 카드 41" })).toBeVisible();
  expect(screen.queryByRole("button", { name: "시작 폼" })).not.toBeInTheDocument();
  expect(screen.getByRole("list")).toHaveClass(...CARD.split(" "), "divide-y", "divide-outline-variant");
  const rows = screen.getAllByRole("listitem");
  expect(rows).toHaveLength(6);
  for (const [index, label] of ["방송 종료", "직접 중지", "8시간 도달", "서버 재시작", "실패", "대기 중"].entries()) {
    expect(rows[index]).toHaveClass("flex", "items-center", "gap-3", "p-4");
    expect(within(rows[index]).getByText(`${formatDateTime(monitor.startedAt)} · ${label}`)).toHaveClass("text-xs", "text-on-surface-variant");
  }
  expect(within(rows[4]).getByText("제목 없음")).toHaveClass("truncate", "font-medium");
  expect(within(rows[4]).getByText("녹화된 내용 없음")).toHaveClass("shrink-0", "text-sm", "text-error");
  expect(within(rows[4]).queryByRole("link")).not.toBeInTheDocument();
  expect(screen.getAllByRole("link", { name: "결과 보기" })).toHaveLength(5);
  const resultLink = within(rows[0]).getByRole("link", { name: "결과 보기" });
  expect(resultLink).toHaveAttribute("href", "/jobs/1");
  expect(resultLink).toHaveClass(...BUTTON_OUTLINE_SM.split(" "), "shrink-0");
  vi.mocked(fetchMonitors).mockResolvedValueOnce({ kind: "ok", items: [monitor] });
  await act(async () => vi.advanceTimersByTime(4999));
  expect(fetchMonitors).toHaveBeenCalledTimes(1);
  await act(async () => vi.advanceTimersByTime(1));
  expect(fetchMonitors).toHaveBeenCalledTimes(2);
  vi.mocked(fetchMonitors).mockResolvedValueOnce({ kind: "ok", items: history });
  await act(async () => fireEvent.click(screen.getByRole("button", { name: "녹화 카드 41" })));
  expect(screen.getByRole("button", { name: "시작 폼" })).toBeVisible();
  expect(vi.getTimerCount()).toBe(0);
  await act(async () => vi.advanceTimersByTime(5000));
  expect(fetchMonitors).toHaveBeenCalledTimes(3);
  vi.mocked(fetchMonitors).mockResolvedValueOnce({ kind: "ok", items: [monitor] });
  await act(async () => fireEvent.click(screen.getByRole("button", { name: "시작 폼" })));
  expect(screen.getByRole("button", { name: "녹화 카드 41" })).toBeVisible();
  expect(vi.getTimerCount()).toBe(1);
  view.unmount();
  expect(vi.getTimerCount()).toBe(0);
});
