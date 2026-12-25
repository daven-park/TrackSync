import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { SEGMENT_LEGEND, type Segment } from "@/lib/segments";
import { SegmentLanes } from "./segment-lanes";

const F1_SEGMENTS: Segment[] = [
  { label: "singing", startTime: 0, endTime: 5, confidence: null },
  { label: "singing", startTime: 8, endTime: 30, confidence: null },
  { label: "talk", startTime: 10, endTime: 15, confidence: null },
  { label: "bgm", startTime: 12, endTime: 14, confidence: null },
  { label: "talk", startTime: 14, endTime: 16, confidence: null },
  { label: "humming", startTime: 26, endTime: 27, confidence: null },
  { label: "bgm", startTime: 6, endTime: 7, confidence: null },
  { label: "talk", startTime: 6.5, endTime: 7.5, confidence: null },
];

function expectLanes(expected: [Segment["label"], [number, number][]][]) {
  const root = screen.getByTestId("segment-lanes");
  expect(root).toHaveAttribute("aria-hidden", "true");
  expect(root).toHaveClass("flex flex-col gap-px", { exact: true });
  const lanes = Array.from(root.querySelectorAll<HTMLDivElement>("[data-lane]"));
  expect(lanes.map((lane) => lane.dataset.lane)).toEqual(expected.map(([label]) => label));
  expected.forEach(([label, positions], index) => {
    const lane = lanes[index];
    expect(lane).toHaveClass("relative h-1 overflow-hidden rounded-full sm:h-1.5", { exact: true });
    const spans = lane.querySelectorAll("span");
    expect(spans).toHaveLength(positions.length);
    positions.forEach(([left, width], i) => {
      const span = spans[i];
      expect(span).toHaveClass(`absolute inset-y-0 ${SEGMENT_LEGEND[label].color}`, { exact: true });
      expect(parseFloat(span.style.left)).toBeCloseTo(left, 3);
      expect(parseFloat(span.style.width)).toBeCloseTo(width, 3);
    });
  });
}

it("draws one lane per present label in priority order", () => {
  const { rerender } = render(<SegmentLanes segments={F1_SEGMENTS} from={0} to={25.4} />);
  expectLanes([
    ["singing", [[0, 19.685], [31.496, 68.504]]],
    ["humming", []],
    ["bgm", [[23.622, 3.937], [47.244, 7.874]]],
    ["talk", [[25.591, 3.937], [39.370, 23.622]]],
  ]);

  rerender(<SegmentLanes segments={F1_SEGMENTS} from={10} to={13} />);
  expectLanes([
    ["singing", [[0, 100]]],
    ["humming", []],
    ["bgm", [[66.667, 33.333]]],
    ["talk", [[0, 100]]],
  ]);

  rerender(<SegmentLanes segments={F1_SEGMENTS.filter((s) => s.label === "talk")} from={10} to={13} />);
  expectLanes([["talk", [[0, 100]]]]);
});
