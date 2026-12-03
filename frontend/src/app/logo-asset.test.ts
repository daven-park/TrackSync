// @vitest-environment node
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const publicLogo = readFileSync(join(__dirname, "../../public/logo.svg"), "utf8");
const designLogo = readFileSync(join(__dirname, "../../../docs/design/logo.svg"), "utf8");

// specs/075 contract: near-black tile, periwinkle bars, near-white dot.
const LOGO_COLORS = ["#0a0a0a", "#b3b9f4", "#fafafa"];

describe("logo.svg", () => {
  it("uses only the service colors, no gradients, and is the same file as the design copy", () => {
    expect(publicLogo).not.toMatch(/Gradient/);
    const colors = [...publicLogo.matchAll(/#[0-9a-fA-F]{6}\b/g)].map((m) => m[0].toLowerCase());
    expect(new Set(colors)).toEqual(new Set(LOGO_COLORS));
    expect(designLogo).toBe(publicLogo);
  });
});
