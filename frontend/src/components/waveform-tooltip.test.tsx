import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import type { Track } from "@/lib/tracks";
import { WaveformTooltip } from "./waveform-tooltip";

const track: Track = { id: 1, title: "Event Horizon", artist: "Younha", kind: "song", method: "manual", note: null, confidence: null, startTime: 0, endTime: 60 };
const tip = (overrides: Partial<Track>) => (
  <WaveformTooltip tracks={[{ ...track, ...overrides }]} time={2} end={60} ratio={0.5} segments={[]} loudness={[]} />
);

it("shows a matching album cover with a fallback for missing or failed artwork", () => {
  const { rerender } = render(tip({}));
  const art = screen.getByAltText("Event Horizon 앨범 표지");
  expect(art.getAttribute("src")).toMatch(/^https:\/\/is\d+-ssl\.mzstatic\.com\//);
  expect(art).toHaveClass("rounded-full");
  fireEvent.error(art);
  expect(screen.getByTestId("album-fallback")).toBeInTheDocument();
  rerender(tip({ artist: "Different artist" }));
  expect(screen.getByTestId("album-fallback")).toBeInTheDocument();
  rerender(tip({ title: null, suggestions: [{ id: "s029", title: "Event Horizon", artist: "Younha" }] }));
  expect(screen.getByAltText("Event Horizon 앨범 표지")).toBeInTheDocument();
  expect(screen.getByText("후보 · Event Horizon · Younha")).toBeVisible();
});
