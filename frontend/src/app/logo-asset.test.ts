// @vitest-environment node
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const publicLogo = readFileSync(join(__dirname, "../../public/logo.svg"), "utf8");
const designLogo = readFileSync(join(__dirname, "../../../docs/design/logo.svg"), "utf8");

// specs/030 contract: warm tile, amber bars, green dot.
const LOGO_COLORS = ["#1d1a15", "#f0a53a", "#6fcf9f"];

describe("logo.svg", () => {
  it("uses only the studio colors, no gradients, and is the same file as the design copy", () => {
    expect(publicLogo).not.toMatch(/Gradient/);
    const colors = [...publicLogo.matchAll(/#[0-9a-fA-F]{6}\b/g)].map((m) => m[0].toLowerCase());
    expect(new Set(colors)).toEqual(new Set(LOGO_COLORS));
    expect(designLogo).toBe(publicLogo);
  });
});
