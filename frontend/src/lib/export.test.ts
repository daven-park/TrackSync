import { describe, expect, it } from "vitest";

import { formatComment, type ExportInput, type ExportTrack } from "./export";

function track(overrides: Partial<ExportTrack> = {}): ExportTrack {
  return { startTime: 872, endTime: null, title: "사건의 지평선", artist: "윤하", confidence: null, ...overrides };
}

function input(overrides: Partial<ExportInput> = {}): ExportInput {
  return { tracks: [track()], durationSeconds: 14400, sourceTitle: null, ...overrides };
}

describe("formatComment", () => {
  it("formats tracks as YouTube comment lines", () => {
    const tracks = [
      track({ startTime: 1690, title: "Hype Boy", artist: "NewJeans" }), // out of order: the function sorts
      track({ startTime: 872.9 }), // seconds under one are dropped
    ];
    expect(formatComment(input({ tracks }))).toBe("00:14:32 윤하 - 사건의 지평선\n00:28:10 NewJeans - Hype Boy");
  });
});
