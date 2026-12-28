import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { exclusiveLabelAt } from "@/lib/segments";
import { LONG_PRESS_MS, TOOLTIP } from "@/lib/waveform";
import { WaveformDetail } from "./waveform-detail";

vi.mock("@/lib/segments", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/segments")>();
  return { ...actual, exclusiveLabelAt: vi.fn(actual.exclusiveLabelAt) };
});

beforeEach(() => {
  vi.mocked(exclusiveLabelAt).mockClear();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

it("colours bars by the exclusive label and memoises them", () => {
  vi.stubGlobal("ResizeObserver", undefined);
  const props = {
    loudness: Array.from({ length: 100 }, () => 60),
    segments: [
      { startTime: 0, endTime: 100, label: "talk" as const, confidence: null },
      { startTime: 50, endTime: 100, label: "singing" as const, confidence: null },
    ],
    end: 100,
    onViewChange: vi.fn(),
  };
  const detail = (start: number, span: number, currentTime: number) => (
    <WaveformDetail {...props} view={{ start, span }} currentTime={currentTime} />
  );
  const bars = () => screen.getByRole("img", { name: "상세 음량 파형" }).querySelectorAll("rect");
  const { rerender } = render(detail(0, 100, 30));
  const full = bars();
  expect(full).toHaveLength(100);
  expect(full[49]).toHaveClass("fill-outline");
  expect(full[50]).toHaveClass("fill-secondary");
  expect(exclusiveLabelAt).toHaveBeenCalledTimes(100);

  rerender(detail(0, 100, 31));
  expect(exclusiveLabelAt).toHaveBeenCalledTimes(100);

  rerender(detail(0, 50, 31));
  const firstHalf = bars();
  expect(firstHalf).toHaveLength(50);
  firstHalf.forEach((bar) => expect(bar).toHaveClass("fill-outline"));
  expect(exclusiveLabelAt).toHaveBeenCalledTimes(150);

  rerender(detail(25, 50, 31));
  const shifted = bars();
  expect(shifted).toHaveLength(50);
  expect(shifted[24]).toHaveClass("fill-outline");
  expect(shifted[25]).toHaveClass("fill-secondary");
  expect(exclusiveLabelAt).toHaveBeenCalledTimes(200);
});

const point = (clientX: number, pointerId = 1) => ({ clientX, pointerId });

function setup() {
  vi.stubGlobal("ResizeObserver", undefined);
  const props = {
    loudness: Array.from({ length: 1800 }, () => 60),
    segments: [{ startTime: 1200, endTime: 1201, label: "singing" as const, confidence: null }],
    end: 1800, view: { start: 1200, span: 600 }, onViewChange: vi.fn(),
  };
  const onSeek = vi.fn();
  const { rerender } = render(<WaveformDetail {...props} currentTime={1350} onSeek={onSeek} />);
  const root = screen.getByTestId("waveform-detail");
  root.getBoundingClientRect = () => new DOMRect(0, 0, 600, 96);
  const captured = new Set<number>();
  root.setPointerCapture = (id) => captured.add(id);
  root.hasPointerCapture = (id) => captured.has(id);
  root.releasePointerCapture = (id) => captured.delete(id);
  return { root, props, rerender, onSeek };
}

it("ignores secondary mouse buttons and keeps touch drags", () => {
  const { root, props, rerender, onSeek } = setup();
  const capture = vi.spyOn(root, "setPointerCapture");
  for (const button of [2, 1]) {
    const mouse = { pointerType: "mouse", button };
    fireEvent.pointerDown(root, { ...point(100), ...mouse });
    expect(screen.queryByTestId("preview-cursor")).toBeNull();
    fireEvent.pointerMove(root, { ...point(300), ...mouse });
    expect(screen.queryByTestId("preview-cursor")).toBeNull();
    fireEvent.pointerUp(root, { ...point(400), ...mouse });
    expect(capture).not.toHaveBeenCalled();
    expect(onSeek).not.toHaveBeenCalled();
    expect(props.onViewChange).not.toHaveBeenCalled();
  }
  expect(fireEvent.contextMenu(root)).toBe(true);
  expect(root).toHaveClass("[-webkit-touch-callout:none]");

  for (const pointerType of ["touch", "mouse"]) {
    onSeek.mockClear();
    const primary = { pointerType, button: 0 };
    fireEvent.pointerDown(root, { ...point(100), ...primary });
    fireEvent.pointerMove(root, { ...point(300), ...primary });
    expect(onSeek).not.toHaveBeenCalled();
    fireEvent.pointerUp(root, { ...point(400), ...primary });
    expect(onSeek).toHaveBeenCalledExactlyOnceWith(1600);
  }

  rerender(<WaveformDetail {...props} currentTime={1350} />);
  expect(screen.getByTestId("waveform-detail")).toHaveClass("[-webkit-touch-callout:none]");
});

it("previews while dragging and seeks once on release", () => {
  const { root, props, rerender, onSeek } = setup();
  expect(screen.getByRole("slider", { name: "재생 위치" })).toBe(root);
  expect(root.tabIndex).toBe(0);
  expect(root).toHaveAttribute("aria-valuemin", "0");
  expect(root).toHaveAttribute("aria-valuemax", "1800");
  expect(root).toHaveAttribute("aria-valuenow", "1350");
  const bars = screen.getByRole("img", { name: "상세 음량 파형" }).querySelectorAll("rect");
  expect(bars).toHaveLength(600);
  expect(bars[0]).toHaveClass("fill-secondary");
  expect(parseFloat(screen.getByTestId("segment-cursor").style.left)).toBeCloseTo(25, 3);

  fireEvent.pointerDown(root, point(100));
  expect(root.hasPointerCapture(1)).toBe(true);
  expect(root).toHaveAttribute("aria-valuenow", "1300");
  fireEvent.pointerMove(root, point(300));
  expect(parseFloat(screen.getByTestId("preview-cursor").style.left)).toBeCloseTo(50, 3);
  expect(root).toHaveAttribute("aria-valuetext", "25:00 · 미분류");
  expect(root).toHaveTextContent("25:00");
  expect(onSeek).not.toHaveBeenCalled();
  fireEvent.pointerUp(root, point(400));
  expect(onSeek).toHaveBeenCalledExactlyOnceWith(1600);
  expect(root.hasPointerCapture(1)).toBe(false);
  expect(screen.queryByTestId("preview-cursor")).toBeNull();
  expect(root).not.toHaveTextContent("25:00");
  expect(props.onViewChange).not.toHaveBeenCalled();

  rerender(<WaveformDetail {...props} currentTime={1199} onSeek={onSeek} />);
  expect(screen.queryByTestId("segment-cursor")).toBeNull();
  onSeek.mockClear();
  fireEvent.pointerDown(root, point(100));
  fireEvent.pointerUp(root, point(100));
  expect(onSeek).toHaveBeenCalledExactlyOnceWith(1300);
});

it("drops the preview on pointer cancel", () => {
  const { root, props, rerender, onSeek } = setup();
  fireEvent.pointerDown(root, point(100));
  fireEvent.pointerDown(root, point(200, 2));
  fireEvent.pointerMove(root, point(300, 2));
  fireEvent.pointerUp(root, point(300, 2));
  expect(root).toHaveAttribute("aria-valuenow", "1300");
  fireEvent.pointerCancel(root, point(100));
  expect(screen.queryByTestId("preview-cursor")).toBeNull();
  fireEvent.pointerDown(root, point(200));
  root.releasePointerCapture(1);
  fireEvent.lostPointerCapture(root, point(200));
  fireEvent.pointerUp(root, point(200));
  expect(screen.queryByTestId("preview-cursor")).toBeNull();
  expect(onSeek).not.toHaveBeenCalled();

  rerender(<WaveformDetail {...props} currentTime={null} onSeek={onSeek} />);
  expect(root).toHaveAttribute("aria-valuenow", "1200");
  rerender(<WaveformDetail {...props} currentTime={null} />);
  expect(root).not.toHaveAttribute("role");
  expect(root).not.toHaveAttribute("tabindex");
  expect(root).not.toHaveAttribute("aria-valuenow");
  fireEvent.pointerDown(root, point(100));
  expect(screen.queryByTestId("preview-cursor")).toBeNull();
});

it("moves the preview with keys and seeks on enter", () => {
  const { root, props, rerender, onSeek } = setup();
  const view = { start: 600, span: 600 };
  const key = (key: string, shiftKey = false) => fireEvent.keyDown(root, { key, shiftKey });
  rerender(<WaveformDetail {...props} view={view} currentTime={1000} onSeek={onSeek} />);
  expect(key("ArrowRight")).toBe(false);
  key("ArrowRight");
  key("ArrowRight", true);
  expect(root).toHaveAttribute("aria-valuetext", "17:50 · 미분류");
  expect(root).toHaveAttribute("aria-valuenow", "1070");
  expect(props.onViewChange).not.toHaveBeenCalled();
  expect(onSeek).not.toHaveBeenCalled();
  expect(key("Enter")).toBe(false);
  expect(key("Enter")).toBe(true);
  expect(onSeek).toHaveBeenCalledExactlyOnceWith(1070);
  expect(screen.queryByTestId("preview-cursor")).toBeNull();

  onSeek.mockClear();
  key("ArrowLeft");
  key("Escape");
  key("Enter");
  expect(root).toHaveAttribute("aria-valuenow", "1000");
  expect(onSeek).not.toHaveBeenCalled();

  rerender(<WaveformDetail {...props} view={view} currentTime={1190} onSeek={onSeek} />);
  key("ArrowRight", true);
  expect(props.onViewChange).toHaveBeenCalledExactlyOnceWith(950, false);
  key("Home");
  expect(props.onViewChange).toHaveBeenLastCalledWith(0, false);
  key("End");
  expect(props.onViewChange).toHaveBeenLastCalledWith(1200, false);
  expect(key(" ")).toBe(false);
  expect(onSeek).toHaveBeenCalledExactlyOnceWith(1800);
});

it("names the labels at the preview for touch and keyboard", () => {
  const { root, props, rerender, onSeek } = setup();
  const segments = [
    { startTime: 1200, endTime: 1500, label: "singing" as const, confidence: null },
    { startTime: 1300, endTime: 1400, label: "talk" as const, confidence: null },
  ];
  const detail = (currentTime: number | null) => (
    <WaveformDetail {...props} segments={segments} currentTime={currentTime} onSeek={onSeek} />
  );
  rerender(detail(null));
  fireEvent.pointerDown(root, { ...point(100), pointerType: "touch" });
  fireEvent.pointerMove(root, { ...point(150), pointerType: "touch" });
  const touch = "22:30 · 완곡 가창 + 대화/소통";
  expect(root.textContent).toBe(touch);
  const tooltip = screen.getByText(touch);
  expect(tooltip).toHaveClass(TOOLTIP, "bg-secondary", "tabular-nums", "text-on-secondary", "translate-x-0");
  expect(parseFloat(tooltip.style.left)).toBeCloseTo(25, 3);
  expect(root.getAttribute("aria-valuetext")).toBe(touch);

  fireEvent.pointerCancel(root, { ...point(150), pointerType: "touch" });
  expect(root.getAttribute("aria-valuetext")).toBe("20:00 · 완곡 가창");
  rerender(detail(1350));
  fireEvent.keyDown(root, { key: "ArrowRight" });
  const keyboard = "22:35 · 완곡 가창 + 대화/소통";
  expect(root.textContent).toBe(keyboard);
  expect(root.getAttribute("aria-valuetext")).toBe(keyboard);
  fireEvent.keyDown(root, { key: "Escape" });
  expect(root.getAttribute("aria-valuetext")).toBe(touch);
  expect(screen.queryByTestId("preview-cursor")).toBeNull();
  expect(onSeek).not.toHaveBeenCalled();
});

it("is read only without a player", () => {
  const { root, props, rerender, onSeek } = setup();
  fireEvent.keyDown(root, { key: "ArrowRight" });
  expect(root).toHaveAttribute("aria-valuenow", "1355");
  rerender(<WaveformDetail {...props} currentTime={null} />);
  expect(screen.queryByRole("slider")).toBeNull();
  for (const attr of ["tabindex", "aria-valuemin", "aria-valuemax", "aria-valuenow", "aria-valuetext"]) {
    expect(root).not.toHaveAttribute(attr);
  }
  expect(screen.queryByTestId("preview-cursor")).toBeNull();
  fireEvent.pointerDown(root, point(100));
  fireEvent.pointerMove(root, point(200));
  expect(root.hasPointerCapture(1)).toBe(false);
  fireEvent.pointerUp(root, point(200));
  expect(fireEvent.keyDown(root, { key: "Home" })).toBe(true);
  fireEvent.keyDown(root, { key: "Enter" });
  expect(screen.queryByTestId("preview-cursor")).toBeNull();
  expect(props.onViewChange).not.toHaveBeenCalled();
  expect(onSeek).not.toHaveBeenCalled();
});

it("lists overlapping labels in the hover tooltip", () => {
  const { root, props, rerender, onSeek } = setup();
  const segments = [
    { startTime: 1200, endTime: 1500, label: "singing" as const, confidence: null },
    { startTime: 1300, endTime: 1400, label: "talk" as const, confidence: null },
  ];
  rerender(<WaveformDetail {...props} segments={segments} currentTime={null} onSeek={onSeek} />);

  for (const [x, text, left, align] of [
    [150, "22:30 · 완곡 가창 + 대화/소통 · 음량 60", 25, "translate-x-0"],
    [300, "25:00 · 미분류 · 음량 60", 50, "-translate-x-1/2"],
    [590, "29:50 · 미분류 · 음량 60", 98.333, "-translate-x-full"],
  ] as const) {
    fireEvent.pointerMove(root, point(x));
    const tooltip = screen.getByText(text);
    expect(tooltip.textContent).toBe(text);
    expect(parseFloat(tooltip.style.left)).toBeCloseTo(left, 3);
    expect(tooltip).toHaveClass(TOOLTIP, align, "bg-surface-container-highest", "text-on-surface");
  }
});

it("shows the time, label and raw loudness on hover", () => {
  const { root, props, rerender, onSeek } = setup();
  const detail = {
    ...props,
    currentTime: null,
    view: { start: 150, span: 1200 },
    segments: [{ ...props.segments[0], startTime: 450, endTime: 451 }],
    loudness: [...Array<number>(450).fill(60), 72, 100, 0],
  };
  rerender(<WaveformDetail {...detail} onSeek={onSeek} />);
  fireEvent.pointerMove(root, point(150));
  const tip = screen.getByText("07:30 · 완곡 가창 · 음량 72");
  expect(parseFloat(tip.style.left)).toBeCloseTo(25, 3);
  fireEvent.pointerDown(root, point(150));
  fireEvent.pointerMove(root, point(151));
  expect(root).not.toHaveTextContent("음량");
  fireEvent.pointerCancel(root, point(151));
  expect(tip).not.toBeInTheDocument();

  rerender(<WaveformDetail {...detail} />);
  fireEvent.pointerMove(root, { ...point(150), buttons: 1 });
  expect(root).not.toHaveTextContent("음량");
  fireEvent.pointerMove(root, point(150.375));
  expect(root).toHaveTextContent("07:30 · 완곡 가창 · 음량 72");
  fireEvent.pointerMove(root, point(151));
  expect(root).toHaveTextContent("07:32 · 미분류 · 음량 0");
  fireEvent.pointerMove(root, point(151.5));
  expect(screen.getByText("07:33 · 미분류")).toBeInTheDocument();
  fireEvent.pointerLeave(root);
  expect(root).not.toHaveTextContent("미분류");
  expect(onSeek).not.toHaveBeenCalled();
});

it("keeps a touch long press from seeking", () => {
  vi.useFakeTimers();
  try {
    const { root, props, onSeek } = setup();
    const down = (pointerType = "touch") =>
      fireEvent.pointerDown(root, { ...point(100), pointerType, button: 0 });
    function checkFinish(seconds?: number) {
      if (seconds === undefined) {
        expect(onSeek).not.toHaveBeenCalled();
      } else {
        expect(onSeek).toHaveBeenCalledTimes(1);
        expect(onSeek.mock.calls[0][0]).toBeCloseTo(seconds, 3);
      }
      expect(props.onViewChange).not.toHaveBeenCalled();
      expect(screen.queryByTestId("preview-cursor")).toBeNull();
      expect(root.hasPointerCapture(1)).toBe(false);
      expect(vi.getTimerCount()).toBe(0);
      onSeek.mockClear();
    }

    for (const pointerType of ["touch", "pen"]) {
      down(pointerType);
      vi.advanceTimersByTime(LONG_PRESS_MS);
      expect(screen.getByTestId("preview-cursor")).toBeInTheDocument();
      expect(root).toHaveAttribute("aria-valuetext", "21:40 · 미분류");
      fireEvent.pointerMove(root, point(103));
      fireEvent.pointerUp(root, point(103));
      checkFinish();
    }

    down();
    vi.advanceTimersByTime(LONG_PRESS_MS - 1);
    fireEvent.pointerUp(root, point(100));
    checkFinish(1300);

    down();
    vi.advanceTimersByTime(LONG_PRESS_MS + 200);
    fireEvent.pointerMove(root, point(300));
    fireEvent.pointerUp(root, point(400));
    checkFinish(1600);

    down();
    fireEvent.pointerMove(root, point(105));
    fireEvent.pointerMove(root, point(100));
    vi.advanceTimersByTime(LONG_PRESS_MS);
    fireEvent.pointerUp(root, point(100));
    checkFinish(1300);

    down("mouse");
    expect(vi.getTimerCount()).toBe(0);
    vi.advanceTimersByTime(LONG_PRESS_MS);
    fireEvent.pointerUp(root, point(100));
    checkFinish(1300);

    down();
    vi.advanceTimersByTime(LONG_PRESS_MS);
    fireEvent.pointerMove(root, point(104));
    fireEvent.pointerUp(root, point(104));
    checkFinish();
    down();
    fireEvent.pointerUp(root, point(100));
    checkFinish(1300);

    down();
    fireEvent.pointerCancel(root, point(100));
    checkFinish();
    down("pen");
    root.releasePointerCapture(1);
    fireEvent.lostPointerCapture(root, point(100));
    checkFinish();
  } finally {
    vi.useRealTimers();
  }
});

it("keeps the hovered song aligned with a moving detail window", () => {
  const { root, props, rerender } = setup();
  const tracks = [{
    id: 1, startTime: 1350, endTime: 1400, title: "별빛", artist: null, kind: "song" as const,
    note: null, confidence: null, method: "manual" as const,
  }];
  rerender(<WaveformDetail {...props} currentTime={null} tracks={tracks} />);
  fireEvent.pointerMove(root, point(150));
  expect(root).toHaveTextContent("별빛");
  rerender(<WaveformDetail {...props} currentTime={null} tracks={tracks} view={{ start: 0, span: 600 }} />);
  expect(root).not.toHaveTextContent("별빛");
  root.getBoundingClientRect = () => new DOMRect(0, 0, 0, 0);
  fireEvent.pointerMove(root, point(150));
  expect(root).toHaveTextContent("00:00");
});
