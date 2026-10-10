import { describe, expect, it } from "vitest";

import { isRecord } from "./guards";

describe("isRecord", () => {
  it("accepts objects and rejects null and primitives", () => {
    expect(isRecord({ a: 1 })).toBe(true);
    expect(isRecord(null)).toBe(false);
    expect(isRecord("text")).toBe(false);
    expect(isRecord(undefined)).toBe(false);
  });
});
