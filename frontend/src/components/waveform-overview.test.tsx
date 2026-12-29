import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { exclusiveLabelAt } from "@/lib/segments";
import type { Track } from "@/lib/tracks";
import { LONG_PRESS_MS } from "@/lib/waveform";
import { WaveformOverview } from "./waveform-overview";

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

it("draws the whole broadcast with the detail window, cursor and markers", () => {
  vi.stubGlobal("ResizeObserver", class {
    constructor(private notify: (entries: { contentRect: { width: number } }[]) => void) {}
    observe() {
      this.notify([{ contentRect: { width: 360 } }]);
    }
    disconnect() {}
  });

  const track: Track = {
    id: 1, kind: "song", title: "첫 곡", startTime: 900, endTime: null,
    artist: null, note: null, confidence: null, method: "manual",
  };
  const props = {
    loudness: Array.from({ length: 3600 }, () => 60),
    segments: [{ startTime: 10, endTime: 40, label: "singing" as const, confidence: null }],
    tracks: [track, { ...track, id: 2, title: null }, { ...track, id: 3, startTime: 3601 }],
    end: 3600,
    view: { start: 1200, span: 600 },
    onViewChange: vi.fn(),
  };
  const onSeek = vi.fn();
  const { rerender } = render(<WaveformOverview {...props} currentTime={1800} onSeek={onSeek} />);
  const overview = screen.getByTestId("waveform-overview");
  expect(overview).toHaveClass("touch-pan-y", "cursor-pointer");
  const svg = screen.getByRole("img", { name: "전체 음량 파형" });
  const bars = svg.querySelectorAll("rect");
  expect(bars).toHaveLength(60);
  expect(bars[0]).toHaveClass("fill-secondary");
  expect(bars[29]).not.toHaveClass("opacity-50");
  expect(bars[30]).toHaveClass("opacity-50");

  const detail = screen.getByTestId("overview-window");
  const cursor = screen.getByTestId("overview-cursor");
  expect(parseFloat(detail.style.left)).toBeCloseTo(33.333, 3);
  expect(parseFloat(detail.style.width)).toBeCloseTo(16.667, 3);
  expect(parseFloat(cursor.style.left)).toBeCloseTo(50, 3);
  for (const element of [detail, cursor]) {
    expect(element).toHaveAttribute("aria-hidden", "true");
    expect(element.className).not.toMatch(/transition|animate/);
  }

  const marker = screen.getByRole("button");
  expect(marker).toHaveClass("size-2.5", "after:size-1.5");
  overview.getBoundingClientRect = () => new DOMRect(0, 0, 360, 64);
  fireEvent.pointerMove(marker, { clientX: 86, buttons: 0 });
  expect(overview).toHaveTextContent("첫 곡");
  expect(overview).toHaveTextContent("00:15:00");
  expect(bars[15]).toHaveAttribute("data-hovered");
  expect(marker).toHaveAccessibleName("첫 곡 00:15:00");
  expect(parseFloat(marker.style.left)).toBeCloseTo(25, 3);
  fireEvent.pointerDown(marker, point(90));
  fireEvent.pointerUp(marker, point(90));
  fireEvent.click(marker);
  expect(onSeek).toHaveBeenCalledExactlyOnceWith(900);

  rerender(<WaveformOverview {...props} currentTime={3601} />);
  expect(parseFloat(cursor.style.left)).toBeCloseTo(100, 3);
  rerender(<WaveformOverview {...props} currentTime={null} loudness={props.loudness.slice(0, 1800)} />);
  expect(screen.queryByTestId("overview-cursor")).toBeNull();
  expect(overview).toHaveClass("cursor-pointer");
  expect(props.onViewChange).toHaveBeenCalledExactlyOnceWith(600, true);
  fireEvent.click(marker);
  expect(props.onViewChange).toHaveBeenLastCalledWith(600, false);
  expect(svg).toHaveAttribute("viewBox", "0 -24 60 148");
  const available = svg.querySelectorAll("rect");
  expect(available).toHaveLength(30);
  expect(available[29]).toHaveAttribute("x", "29.15");
});

function renderOverview(end: number) {
  vi.stubGlobal("ResizeObserver", undefined);
  const props = {
    loudness: Array.from({ length: end }, () => 50),
    segments: [
      { startTime: 0, endTime: end, label: "talk" as const, confidence: null },
      { startTime: end / 2, endTime: end, label: "singing" as const, confidence: null },
    ],
    tracks: [],
    end,
    view: { start: 0, span: end },
    onViewChange: vi.fn(),
  };
  const { rerender } = render(<WaveformOverview {...props} currentTime={0} />);
  const bars = screen.getByRole("img", { name: "전체 음량 파형" }).querySelectorAll("rect");
  return { bars, props, rerender };
}

it("colours bars by the exclusive label and memoises them", () => {
  const { bars, props, rerender } = renderOverview(240);
  expect(bars).toHaveLength(240);
  expect(bars[0]).toHaveClass("fill-outline");
  expect(bars[119]).toHaveClass("fill-outline");
  expect(bars[120]).toHaveClass("fill-secondary");
  expect(bars[239]).toHaveClass("fill-secondary");
  expect(exclusiveLabelAt).toHaveBeenCalledTimes(240);

  rerender(<WaveformOverview {...props} currentTime={30} />);
  expect(exclusiveLabelAt).toHaveBeenCalledTimes(240);
  rerender(<WaveformOverview {...props} currentTime={30} segments={[...props.segments]} />);
  expect(exclusiveLabelAt).toHaveBeenCalledTimes(480);
});

it("labels a short overview at the centres of the bars it draws", () => {
  const { bars } = renderOverview(100);
  expect(bars).toHaveLength(100);
  expect(bars[0]).toHaveClass("fill-outline");
  expect(bars[49]).toHaveClass("fill-outline");
  expect(bars[50]).toHaveClass("fill-secondary");
  expect(bars[99]).toHaveClass("fill-secondary");
  expect(exclusiveLabelAt).toHaveBeenCalledTimes(100);
});

function setupPointer() {
  vi.stubGlobal("ResizeObserver", undefined);
  const onSeek = vi.fn();
  const onViewChange = vi.fn();
  const props = {
    loudness: [], segments: [], tracks: [], end: 3600, currentTime: null,
    view: { start: 0, span: 600 }, onViewChange,
  };
  const { rerender } = render(<WaveformOverview {...props} onSeek={onSeek} />);
  const root = screen.getByTestId("waveform-overview");
  root.getBoundingClientRect = () => new DOMRect(0, 0, 360, 48);
  const captured = new Set<number>();
  root.setPointerCapture = vi.fn((id) => captured.add(id));
  root.hasPointerCapture = (id) => captured.has(id);
  root.releasePointerCapture = vi.fn((id) => captured.delete(id));
  return { root, detail: screen.getByTestId("overview-window"), onSeek, onViewChange, props, rerender };
}

const point = (clientX: number, pointerId = 1) => ({ clientX, pointerId });

it("seeks once on a press and only pans on a window drag", () => {
  const { root, detail, onSeek, onViewChange, props, rerender } = setupPointer();
  fireEvent.pointerDown(root, point(180));
  expect(onSeek).not.toHaveBeenCalled();
  fireEvent.pointerUp(root, point(180));
  expect(onSeek).toHaveBeenCalledExactlyOnceWith(1800);
  expect(onViewChange).toHaveBeenCalledExactlyOnceWith(1500, true);
  expect(root.releasePointerCapture).toHaveBeenCalledWith(1);

  for (const dx of [3, 4]) {
    fireEvent.pointerDown(root, point(180));
    fireEvent.pointerMove(root, point(180 + dx));
    fireEvent.pointerUp(root, point(180 + dx));
    expect(onSeek.mock.lastCall?.[0]).toBeCloseTo((180 + dx) * 10, 3);
  }
  expect(onSeek).toHaveBeenCalledTimes(3);
  vi.clearAllMocks();
  fireEvent.pointerDown(root, point(180));
  fireEvent.pointerMove(root, point(175));
  expect(onViewChange).toHaveBeenLastCalledWith(1450, false);
  fireEvent.pointerUp(root, point(180));
  fireEvent.pointerDown(root, point(180));
  fireEvent.pointerUp(root, point(185));
  expect(onViewChange).toHaveBeenLastCalledWith(expect.closeTo(1550, 6), false);
  onViewChange.mockClear();
  expect(onSeek).not.toHaveBeenCalled();

  fireEvent.pointerDown(detail, point(30));
  fireEvent.pointerMove(root, point(66));
  expect(onViewChange).toHaveBeenCalledExactlyOnceWith(360, false);
  fireEvent.pointerUp(root, point(66));
  expect(onSeek).not.toHaveBeenCalled();

  rerender(<WaveformOverview {...props} />);
  onViewChange.mockClear();
  fireEvent.pointerDown(root, point(180));
  fireEvent.pointerUp(root, point(180));
  expect(onViewChange).toHaveBeenCalledExactlyOnceWith(1500, false);
  onViewChange.mockClear();
  fireEvent.pointerDown(detail, point(30));
  fireEvent.pointerMove(root, point(66));
  fireEvent.pointerUp(root, point(66));
  expect(onViewChange).toHaveBeenCalledExactlyOnceWith(360, false);
  expect(onSeek).not.toHaveBeenCalled();
});

it("centres clicks inside the window and tracks off-centre drags through release", () => {
  const { root, detail, onSeek, onViewChange } = setupPointer();
  fireEvent.pointerDown(detail, point(45));
  fireEvent.pointerUp(root, point(45));
  expect(onSeek).toHaveBeenCalledExactlyOnceWith(450);
  expect(onViewChange).toHaveBeenCalledExactlyOnceWith(150, true);
  fireEvent.pointerDown(detail, point(10));
  fireEvent.pointerMove(root, point(120));
  expect(onViewChange).toHaveBeenLastCalledWith(900, false);
  fireEvent.pointerUp(root, point(130));
  expect(onViewChange).toHaveBeenLastCalledWith(1000, false);
  expect(onSeek).toHaveBeenCalledTimes(1);
});

it("ignores secondary mouse buttons", () => {
  const { root, detail, onSeek, onViewChange } = setupPointer();
  for (const button of [2, 1]) {
    for (const [target, start, end] of [[root, 180, 180], [detail, 30, 66]] as const) {
      const down = { ...point(start), pointerType: "mouse", button };
      const up = { ...down, clientX: end };
      fireEvent.pointerDown(target, down);
      expect(root.hasPointerCapture(1)).toBe(false);
      fireEvent.pointerMove(root, up);
      fireEvent.pointerUp(root, up);
      expect(onSeek).not.toHaveBeenCalled();
      expect(onViewChange).not.toHaveBeenCalled();
    }
  }
  expect(fireEvent.contextMenu(root)).toBe(true);

  for (const pointerType of ["mouse", "touch"]) {
    const press = { ...point(180), pointerType, button: 0 };
    fireEvent.pointerDown(root, press);
    fireEvent.pointerUp(root, press);
    expect(onSeek).toHaveBeenCalledExactlyOnceWith(1800);
    onSeek.mockClear();
  }
});

it("ignores a cancelled pointer", () => {
  const { root, detail, onSeek, onViewChange } = setupPointer();
  fireEvent.pointerDown(root, point(180));
  expect(root.hasPointerCapture(1)).toBe(true);
  fireEvent.pointerDown(root, point(90, 2));
  fireEvent.pointerUp(root, point(90, 2));
  fireEvent.pointerCancel(root, point(180));
  fireEvent.pointerUp(root, point(180));
  fireEvent.pointerDown(detail, point(30));
  root.releasePointerCapture(1);
  fireEvent.lostPointerCapture(root, point(30));
  fireEvent.pointerMove(root, point(66));
  fireEvent.pointerUp(root, point(66));
  expect(onSeek).not.toHaveBeenCalled();
  expect(onViewChange).not.toHaveBeenCalled();
});

it("keeps a touch long press from seeking", () => {
  vi.useFakeTimers();
  try {
    const { root, detail, onSeek, onViewChange } = setupPointer();
    const touch = { ...point(180), pointerType: "touch", button: 0 };
    for (const pointerType of ["touch", "pen"]) {
      const press = { ...touch, pointerType };
      fireEvent.pointerDown(root, press);
      expect(root.hasPointerCapture(1)).toBe(true);
      vi.advanceTimersByTime(LONG_PRESS_MS);
      fireEvent.pointerUp(root, { ...press, clientX: 182 });
      expect(onSeek).not.toHaveBeenCalled();
      expect(onViewChange).not.toHaveBeenCalled();
      expect(root.hasPointerCapture(1)).toBe(false);
      expect(vi.getTimerCount()).toBe(0);

      fireEvent.pointerDown(root, press);
      vi.advanceTimersByTime(LONG_PRESS_MS - 1);
      fireEvent.pointerUp(root, press);
      expect(onSeek).toHaveBeenCalledExactlyOnceWith(1800);
      expect(onViewChange).toHaveBeenCalledExactlyOnceWith(1500, true);
      expect(vi.getTimerCount()).toBe(0);
      onSeek.mockClear();
      onViewChange.mockClear();
    }

    const mouse = { ...touch, pointerType: "mouse" };
    fireEvent.pointerDown(root, mouse);
    expect(vi.getTimerCount()).toBe(0);
    vi.advanceTimersByTime(LONG_PRESS_MS);
    fireEvent.pointerUp(root, mouse);
    expect(onSeek).toHaveBeenCalledExactlyOnceWith(1800);
    expect(onViewChange).toHaveBeenCalledExactlyOnceWith(1500, true);
    onSeek.mockClear();
    onViewChange.mockClear();

    fireEvent.pointerDown(detail, { ...touch, clientX: 30 });
    expect(vi.getTimerCount()).toBe(1);
    vi.advanceTimersByTime(LONG_PRESS_MS);
    fireEvent.pointerMove(root, { ...touch, clientX: 66 });
    fireEvent.pointerUp(root, { ...touch, clientX: 66 });
    expect(onViewChange).toHaveBeenCalledExactlyOnceWith(360, false);
    expect(onSeek).not.toHaveBeenCalled();
    expect(vi.getTimerCount()).toBe(0);

    onViewChange.mockClear();
    for (const end of [fireEvent.pointerCancel, fireEvent.lostPointerCapture]) {
      fireEvent.pointerDown(root, touch);
      expect(vi.getTimerCount()).toBe(1);
      end(root, touch);
      expect(vi.getTimerCount()).toBe(0);
      expect(root.hasPointerCapture(1)).toBe(false);
      expect(onSeek).not.toHaveBeenCalled();
      expect(onViewChange).not.toHaveBeenCalled();
    }
  } finally {
    vi.useRealTimers();
  }
});


it("centres the focus indicator over the selected quiet bar and keeps the viewport width exact", () => {
  const { root, detail, props, rerender } = setupPointer();
  rerender(<WaveformOverview {...props} loudness={Array(3600).fill(1)} />);
  expect(detail).not.toHaveClass("inset-ring-2");
  expect(detail).toHaveClass("pointer-events-none");
  expect(screen.getByTestId("overview-range-line")).toBeInTheDocument();
  for (const [x, index] of [[0, 0], [118, 78], [360, 239]]) {
    fireEvent.pointerMove(root, { clientX: x, buttons: 0 });
    const bar = root.querySelectorAll("rect")[index];
    expect(bar).toHaveAttribute("data-hovered");
    expect(Number(bar.getAttribute("height"))).toBeGreaterThanOrEqual(32);
    expect(parseFloat(screen.getByTestId("overview-focus").style.left)).toBeCloseTo((index + 0.5) / 240 * 100);
  }
  fireEvent.pointerLeave(root);
  expect(screen.queryByTestId("overview-focus")).toBeNull();
});

it("connects a narrow selection to the detail width and clears it at full span", () => {
  const { props, rerender } = setupPointer();
  rerender(<WaveformOverview {...props} view={{ start: 3510, span: 90 }} />);
  const range = screen.getByTestId("overview-window");
  expect(range).toHaveStyle({ left: "97.5%", width: "2.5%" });
  expect(screen.getByTestId("overview-connector").style.clipPath)
    .toBe("polygon(97.5% 0, 100% 0, 100% 100%, 0 100%)");
  rerender(<WaveformOverview {...props} view={{ start: 0, span: props.end }} />);
  expect(screen.queryByTestId("overview-window")).toBeNull();
  expect(screen.queryByTestId("overview-connector")).toBeNull();
});
