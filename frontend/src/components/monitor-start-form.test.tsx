import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { startMonitor, type StartResult } from "@/lib/monitors";
import { MonitorStartForm } from "./monitor-start-form";
import { BUTTON_PRIMARY, CARD, ICON, INPUT } from "./ui";

vi.mock("@/lib/monitors", () => ({ startMonitor: vi.fn() }));
afterEach(() => vi.clearAllMocks());
const url = "https://www.youtube.com/watch?v=liveStream1";

it("requires a URL and consent, explains recording and notifies after a successful start", async () => {
  const onStarted = vi.fn();
  render(<MonitorStartForm onStarted={onStarted} />);
  expect(screen.getByRole("region", { name: "모니터 시작" })).toHaveClass(...CARD.split(" "), "flex", "flex-col", "gap-4", "p-4", "md:p-6");
  expect(screen.getByRole("heading", { name: "모니터 시작" }).querySelector("svg")).toHaveClass("size-5", "shrink-0", "text-secondary");
  expect(screen.getByText("방송 중인 YouTube 라이브 주소를 넣으면 녹화하면서 노래 구간을 찾고, 방송이 끝나면 결과 화면으로 정리해요.")).toHaveClass("text-sm", "text-on-surface-variant");
  const note = screen.getByRole("note");
  expect(note).toHaveTextContent("본인 방송이나 방송인에게 허락받은 방송만 모니터링하세요");
  expect(note).toHaveTextContent("녹화한 오디오는 분석에만 쓰고, 분석이 끝나면 지워요. 한 번에 1개, 최대 8시간까지 녹화해요.");
  expect(note).toHaveClass("flex", "items-start", "gap-3", "rounded-xl", "border", "border-outline-variant", "bg-surface-container-low", "p-4", "text-sm");
  expect(note.querySelector("svg")).toHaveClass("size-5", "shrink-0", "text-warning");
  const input = screen.getByLabelText("라이브 주소");
  expect(input).toHaveAttribute("type", "url");
  expect(input).toHaveAttribute("placeholder", "https://www.youtube.com/watch?v=…");
  expect(input).toHaveClass(...INPUT.split(" "));
  const button = screen.getByRole("button", { name: "모니터 시작" });
  const checkbox = screen.getByRole("checkbox", { name: "본인 방송이거나 허락받은 방송이에요" });
  const form = screen.getByRole("form", { name: "라이브 모니터 시작" });
  expect(button).toHaveClass(...BUTTON_PRIMARY.split(" "));
  expect(button.querySelector("svg")).toHaveClass(...ICON.split(" "));
  expect(button).toBeDisabled();
  fireEvent.submit(form);
  expect(startMonitor).not.toHaveBeenCalled();
  fireEvent.change(input, { target: { value: url } });
  expect(button).toBeDisabled();
  fireEvent.submit(form);
  expect(startMonitor).not.toHaveBeenCalled();
  fireEvent.click(checkbox);
  expect(button).toBeEnabled();
  fireEvent.change(input, { target: { value: "" } });
  expect(button).toBeDisabled();
  fireEvent.change(input, { target: { value: url } });
  let finish: (result: StartResult) => void = () => {};
  vi.mocked(startMonitor).mockReturnValueOnce(new Promise((resolve) => { finish = resolve; }));
  fireEvent.submit(form);
  expect(startMonitor).toHaveBeenCalledExactlyOnceWith(url);
  expect(button).toBeDisabled();
  expect(onStarted).not.toHaveBeenCalled();
  fireEvent.submit(form);
  expect(startMonitor).toHaveBeenCalledTimes(1);
  await act(async () => finish({ kind: "ok", monitor: {
    jobId: 41, url, title: null, channelName: null, thumbnailUrl: null, status: "recording",
    startedAt: "2026-12-05T12:00:00Z", endedAt: null, stopReason: null,
    detectedSegments: 0, lastDetectedSeconds: null, maxSeconds: 28800,
  } }));
  expect(onStarted).toHaveBeenCalledTimes(1);
  expect(button).toBeEnabled();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});

it("shows the contracted error messages and clears the previous error on retry", async () => {
  const onStarted = vi.fn();
  render(<MonitorStartForm onStarted={onStarted} />);
  fireEvent.change(screen.getByLabelText("라이브 주소"), { target: { value: url } });
  fireEvent.click(screen.getByRole("checkbox"));
  const cases: [StartResult, string][] = [
    [{ kind: "invalid", detail: "not a live stream" }, "지금 방송 중인 YouTube 라이브 주소를 넣어 주세요"],
    [{ kind: "invalid", detail: "the stream has not started yet" }, "아직 시작하지 않은 방송이에요. 방송이 시작되면 다시 시도해 주세요"],
    [{ kind: "invalid", detail: "invalid YouTube URL" }, "YouTube 라이브 주소를 확인해 주세요"],
    [{ kind: "busy" }, "이미 녹화 중인 모니터가 있어요"],
    [{ kind: "unverified" }, "이메일 인증을 마치면 모니터를 시작할 수 있어요"],
    [{ kind: "failed" }, "모니터를 시작하지 못했어요. 잠시 후 다시 시도해 주세요"],
  ];
  for (const [result, message] of cases) {
    let finish: (value: StartResult) => void = () => {};
    vi.mocked(startMonitor).mockReturnValueOnce(new Promise((resolve) => { finish = resolve; }));
    fireEvent.submit(screen.getByRole("form"));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    await act(async () => finish(result));
    expect(screen.getByRole("alert")).toHaveTextContent(message);
    expect(screen.getByRole("alert")).toHaveClass("text-sm", "text-error");
    expect(screen.getByRole("button", { name: "모니터 시작" })).toBeEnabled();
  }
  expect(onStarted).not.toHaveBeenCalled();
});
