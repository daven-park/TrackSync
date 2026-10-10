import { afterEach, describe, expect, it } from "vitest";

import { formatDateTime, formatDuration } from "./format";

const originalTz = process.env.TZ;

describe("format", () => {
  afterEach(() => {
    if (originalTz === undefined) delete process.env.TZ;
    else process.env.TZ = originalTz;
  });

  it("formats a UTC timestamp in the viewer's local time", () => {
    process.env.TZ = "Asia/Seoul";
    expect(formatDateTime("2026-10-10T03:05:00Z")).toBe("2026.10.10 12:05");

    process.env.TZ = "America/Los_Angeles";
    expect(formatDateTime("2026-10-10T03:05:00Z")).toBe("2026.10.09 20:05");
  });

  it("formats durations", () => {
    expect(formatDuration(15158)).toBe("4시간 12분");
    expect(formatDuration(2700)).toBe("45분");
    expect(formatDuration(null)).toBe("—");
  });
});
