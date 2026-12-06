import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { stopMonitor, type Monitor } from "@/lib/monitors";
import { LiveMonitorCard } from "./live-monitor-card";
import { BUTTON_OUTLINE, CARD, ICON } from "./ui";

vi.mock("@/lib/monitors", () => ({ stopMonitor: vi.fn() }));
afterEach(() => { vi.useRealTimers(); vi.clearAllMocks(); });
const monitor: Monitor = {
  jobId: 41, url: "https://www.youtube.com/watch?v=liveStream1", title: "노래방송", channelName: "Ine",
  thumbnailUrl: null, status: "recording", startedAt: "2026-12-05T12:00:00Z", endedAt: null,
  stopReason: null, detectedSegments: 2, lastDetectedSeconds: null, maxSeconds: 28800,
};

it("updates elapsed recording time and detection details and cleans up its timer", () => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date("2026-12-05T12:00:05Z"));
  const view = render(<LiveMonitorCard monitor={monitor} onStopped={vi.fn()} />);
  expect(screen.getByRole("region", { name: "녹화 중인 모니터" })).toHaveClass(...CARD.split(" "), "flex", "flex-col", "gap-4", "p-4", "md:p-6");
  expect(screen.getByText("녹화 중")).toHaveClass("inline-flex", "items-center", "gap-2", "rounded-full", "bg-error/10", "px-3", "py-1", "text-sm", "font-semibold", "text-error");
  expect(screen.getByText("녹화 중").firstElementChild).toHaveAttribute("aria-hidden", "true");
  expect(screen.getByText("녹화 중").firstElementChild).toHaveClass("size-2", "rounded-full", "bg-error", "animate-pulse");
  expect(screen.getByText("노래방송")).toHaveClass("truncate", "text-lg", "font-semibold");
  expect(screen.getByText("Ine")).toHaveClass("truncate", "text-sm", "text-on-surface-variant");
  expect(screen.getByText("00:00:05 / 08:00:00")).toHaveClass("font-mono", "text-sm", "tabular-nums", "text-on-surface");
  const bar = screen.getByRole("progressbar", { name: "녹화 시간" });
  expect(bar).toHaveAttribute("aria-valuemin", "0");
  expect(bar).toHaveAttribute("aria-valuemax", "28800");
  expect(bar).toHaveAttribute("aria-valuenow", "5");
  expect(bar).toHaveClass("h-2", "rounded-full", "bg-surface-container");
  expect(bar.firstElementChild).toHaveClass("h-full", "rounded-full", "bg-secondary");
  expect(bar.firstElementChild).toHaveStyle({ width: `${5 / 28800 * 100}%` });
  expect(screen.getByText("감지한 노래 구간")).toHaveClass("text-on-surface-variant");
  expect(screen.getByText("2개")).toHaveClass("text-2xl", "font-bold", "tabular-nums");
  expect(screen.getByText("마지막 감지")).toBeVisible();
  expect(screen.getByText("아직 없음")).toHaveClass("font-mono", "text-lg", "tabular-nums");
  expect(screen.getByText("노래 구간은 10분마다 확인해요. 감지하면 알림으로 알려 드려요.")).toHaveClass("text-xs", "text-on-surface-variant");
  act(() => vi.advanceTimersByTime(1000));
  expect(screen.getByText("00:00:06 / 08:00:00")).toBeVisible();
  expect(bar).toHaveAttribute("aria-valuenow", "6");
  view.rerender(<LiveMonitorCard monitor={{ ...monitor, title: null, lastDetectedSeconds: 1834 }} onStopped={vi.fn()} />);
  expect(screen.getByText("제목 없음")).toBeVisible();
  expect(screen.getByText("00:30:34")).toBeVisible();
  expect(vi.getTimerCount()).toBe(1);
  view.unmount();
  expect(vi.getTimerCount()).toBe(0);
});

it("disables stopping while sending, explains failure and calls back after success", async () => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date("2026-12-05T12:00:05Z"));
  const onStopped = vi.fn();
  render(<LiveMonitorCard monitor={monitor} onStopped={onStopped} />);
  const button = screen.getByRole("button", { name: "중지하고 분석" });
  expect(button).toHaveAttribute("type", "button");
  expect(button).toHaveClass(...BUTTON_OUTLINE.split(" "));
  expect(button.querySelector("svg")).toHaveClass(...ICON.split(" "));
  for (const success of [false, true]) {
    let finish: (result: boolean) => void = () => {};
    vi.mocked(stopMonitor).mockReturnValueOnce(new Promise((resolve) => { finish = resolve; }));
    fireEvent.click(button);
    expect(stopMonitor).toHaveBeenLastCalledWith(41);
    expect(button).toBeDisabled();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    fireEvent.click(button);
    expect(stopMonitor).toHaveBeenCalledTimes(success ? 2 : 1);
    await act(async () => finish(success));
    expect(button).toBeEnabled();
    if (!success) {
      expect(screen.getByRole("alert")).toHaveTextContent("중지하지 못했어요. 잠시 후 다시 시도해 주세요");
      expect(screen.getByRole("alert")).toHaveClass("text-error");
      expect(onStopped).not.toHaveBeenCalled();
    }
  }
  expect(onStopped).toHaveBeenCalledTimes(1);
});
