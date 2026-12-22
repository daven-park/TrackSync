import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Track } from "@/lib/tracks";
import { WaveformOverview } from "./waveform-overview";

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
    segments: [{ startTime: 10, endTime: 30, label: "singing" as const, confidence: null }],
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
  expect(bars).toHaveLength(90);
  expect(bars[0]).toHaveClass("fill-secondary");
  expect(bars[44]).not.toHaveClass("opacity-50");
  expect(bars[45]).toHaveClass("opacity-50");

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
  expect(marker).toHaveAccessibleName("첫 곡 00:15:00");
  expect(parseFloat(marker.style.left)).toBeCloseTo(25, 3);
  fireEvent.click(marker);
  expect(onSeek).toHaveBeenCalledExactlyOnceWith(900);

  rerender(<WaveformOverview {...props} currentTime={3601} />);
  expect(parseFloat(cursor.style.left)).toBeCloseTo(100, 3);
  rerender(<WaveformOverview {...props} currentTime={null} loudness={props.loudness.slice(0, 1800)} />);
  expect(screen.queryByTestId("overview-cursor")).toBeNull();
  expect(overview).not.toHaveClass("cursor-pointer");
  expect(marker).toBeDisabled();
  expect(svg).toHaveAttribute("viewBox", "0 0 90 100");
  const available = svg.querySelectorAll("rect");
  expect(available).toHaveLength(45);
  expect(available[44]).toHaveAttribute("x", "44.15");
});
