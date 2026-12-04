import { afterEach, describe, expect, it } from "vitest";

import { formatDateTime, formatDuration, formatElapsed } from "./format";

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

  it("formats an elapsed time", () => {
    expect(formatElapsed(45)).toBe("45초");
    expect(formatElapsed(78)).toBe("1분 18초");
    expect(formatElapsed(3725)).toBe("1시간 2분");
    expect(formatElapsed(77.6)).toBe("1분 18초");
    expect(formatElapsed(0)).toBe("0초");
    expect(formatElapsed(59.4)).toBe("59초");
    expect(formatElapsed(59.5)).toBe("1분 0초");
    expect(formatElapsed(3599.4)).toBe("59분 59초");
    expect(formatElapsed(3599.5)).toBe("1시간 0분");
  });

  it("formats durations", () => {
    expect(formatDuration(15158)).toBe("4시간 12분");
    expect(formatDuration(2700)).toBe("45분");
    expect(formatDuration(null)).toBe("—");
  });
});
