import { describe, expect, it } from "vitest";

import { formatTimestamp, parseTimestamp } from "./timecode";

describe("parseTimestamp", () => {
  it("parses timestamps", () => {
    expect(parseTimestamp("1:02:03")).toBe(3723);
    expect(parseTimestamp("00:14:32")).toBe(872);
    expect(parseTimestamp("14:32")).toBe(872);
    expect(parseTimestamp("45")).toBe(45);
    expect(parseTimestamp("  14:32 ")).toBe(872);
    expect(parseTimestamp("100:00:00")).toBe(360000);
  });

  it("rejects what is not a timestamp", () => {
    for (const text of ["1:60", "60:00", "90", "abc", "", "  ", "1:2:3:4", "1::3", "-5", "1.5", "1:0x", "1".repeat(400) + ":00:00"]) {
      expect(parseTimestamp(text), text).toBeNull();
    }
  });
});

describe("formatTimestamp", () => {
  it("formats timestamps", () => {
    expect(formatTimestamp(872, true)).toBe("00:14:32");
    expect(formatTimestamp(872, false)).toBe("14:32");
    expect(formatTimestamp(3723, true)).toBe("01:02:03");
    expect(formatTimestamp(874.9, false)).toBe("14:34");
    expect(formatTimestamp(4510, false)).toBe("75:10");
  });
});
