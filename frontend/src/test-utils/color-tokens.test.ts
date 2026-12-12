// @vitest-environment node
import { describe, expect, it } from "vitest";
import { blockAfter, contrast, hueAndSaturation, tokenValues } from "./color-tokens";

describe("color token test helpers", () => {
  it("reads the block after nested anchors and its hex tokens", () => {
    const css = "a { --color-x: #000000 } @media dark { :root { --color-y: #FFFFFF; --other: 1px } }";

    expect(tokenValues(blockAfter(css, "@media dark", ":root"))).toEqual(new Map([["--color-y", "#FFFFFF"]]));
  });

  it("names the missing anchor", () => {
    expect(() => blockAfter("a { }", "@theme")).toThrow('globals.css has no "@theme"');
  });

  it("computes hue and saturation, and none for greys", () => {
    expect(hueAndSaturation("#ff0000")).toEqual({ hue: 0, saturation: 1 });
    expect(hueAndSaturation("#00ff00").hue).toBe(120);
    expect(hueAndSaturation("#0000ff").hue).toBe(240);
    expect(hueAndSaturation("#7c3aed").hue).toBeCloseTo(262, 0);
    expect(hueAndSaturation("#808080")).toEqual({ hue: 0, saturation: 0 });
  });

  it("computes the WCAG contrast ratio", () => {
    expect(contrast("#000000", "#ffffff")).toBeCloseTo(21, 5);
    expect(contrast("#ffffff", "#000000")).toBeCloseTo(21, 5);
    expect(contrast("#777777", "#777777")).toBe(1);
  });
});
