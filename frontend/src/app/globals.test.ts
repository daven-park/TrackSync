// @vitest-environment node
import { describe, expect, it } from "vitest";
import {
  blockAfter,
  contrast,
  darkTokens,
  globalsCss,
  hueAndSaturation,
  lightTokens,
} from "@/test-utils/color-tokens";

// The required tokens listed in specs/006-app-shell/contract.md.
const REQUIRED_TOKENS = [
  "--color-background",
  "--color-on-background",
  "--color-surface",
  "--color-surface-container-lowest",
  "--color-surface-container-low",
  "--color-surface-container",
  "--color-surface-container-high",
  "--color-surface-container-highest",
  "--color-on-surface",
  "--color-on-surface-variant",
  "--color-outline",
  "--color-outline-variant",
  "--color-primary",
  "--color-on-primary",
  "--color-primary-container",
  "--color-on-primary-container",
  "--color-secondary",
  "--color-on-secondary",
  "--color-tertiary",
  "--color-on-tertiary",
  "--color-error",
  "--color-on-error",
  "--color-error-container",
  "--color-on-error-container",
];

function colorTokens(block: string): string[] {
  return [...block.matchAll(/(--color-[a-z-]+)\s*:/g)].map((m) => m[1]).sort();
}

describe("globals.css color tokens", () => {
  const light = colorTokens(blockAfter(globalsCss, "@theme static"));
  const dark = colorTokens(blockAfter(globalsCss, "@media (prefers-color-scheme: dark)", ":root"));

  it("defines the same --color-* names in the light and dark blocks", () => {
    expect(dark).toEqual(light);
  });

  it("defines every required token", () => {
    expect(light).toEqual(expect.arrayContaining(REQUIRED_TOKENS));
  });
});

// specs/030 contract: the studio palette. `surface` equals `background`, `on-background` equals `on-surface`.
const STUDIO = {
  light: {
    "--color-background": "#f6f1e7",
    "--color-surface": "#f6f1e7",
    "--color-on-background": "#211d17",
    "--color-on-surface": "#211d17",
    "--color-surface-container-lowest": "#fffdf8",
    "--color-surface-container-low": "#f0eadd",
    "--color-surface-container": "#e9e1d1",
    "--color-surface-container-high": "#e0d7c4",
    "--color-surface-container-highest": "#d6ccb6",
    "--color-on-surface-variant": "#5a5243",
    "--color-outline": "#7d7362",
    "--color-outline-variant": "#cfc5b0",
    "--color-primary": "#9a4b05",
    "--color-on-primary": "#ffffff",
    "--color-primary-container": "#f4c27c",
    "--color-on-primary-container": "#3a2200",
    "--color-secondary": "#255f86",
    "--color-on-secondary": "#ffffff",
    "--color-tertiary": "#1c6a44",
    "--color-on-tertiary": "#ffffff",
    "--color-error": "#b3261e",
    "--color-on-error": "#ffffff",
    "--color-error-container": "#f9dcd7",
    "--color-on-error-container": "#5c0f0a",
  },
  dark: {
    "--color-background": "#16140f",
    "--color-surface": "#16140f",
    "--color-on-background": "#ece5d8",
    "--color-on-surface": "#ece5d8",
    "--color-surface-container-lowest": "#0f0d0a",
    "--color-surface-container-low": "#1d1a15",
    "--color-surface-container": "#25211b",
    "--color-surface-container-high": "#2f2a23",
    "--color-surface-container-highest": "#3a342c",
    "--color-on-surface-variant": "#bfb6a4",
    "--color-outline": "#8d8473",
    "--color-outline-variant": "#4b453a",
    "--color-primary": "#f0a53a",
    "--color-on-primary": "#2b1900",
    "--color-primary-container": "#6b4208",
    "--color-on-primary-container": "#ffdcae",
    "--color-secondary": "#7fb4de",
    "--color-on-secondary": "#07263d",
    "--color-tertiary": "#6fcf9f",
    "--color-on-tertiary": "#00311e",
    "--color-error": "#ff8a7a",
    "--color-on-error": "#4a0903",
    "--color-error-container": "#7a1e14",
    "--color-on-error-container": "#ffdad4",
  },
};

describe("studio palette", () => {
  it("uses the studio palette values in the light and dark blocks", () => {
    expect(Object.fromEntries(lightTokens())).toEqual(STUDIO.light);
    expect(Object.fromEntries(darkTokens())).toEqual(STUDIO.dark);
  });

  it("has no purple or indigo token", () => {
    const PURPLE_TO_INDIGO = [250, 320]; // the hues of the old violet/indigo primary and its gradient
    for (const [theme, tokens] of [["light", lightTokens()], ["dark", darkTokens()]] as const) {
      for (const [name, hex] of tokens) {
        const { hue, saturation } = hueAndSaturation(hex);
        const purple = saturation > 0.15 && hue >= PURPLE_TO_INDIGO[0] && hue <= PURPLE_TO_INDIGO[1];
        expect(purple, `${theme} ${name} ${hex}`).toBe(false);
      }
    }
  });

  it("keeps text tokens at 4.5:1 on their surfaces and outlines at 3:1", () => {
    const TEXT = ["on-surface", "on-surface-variant", "primary", "secondary", "tertiary", "error"];
    const SURFACES = ["background", "surface-container-lowest", "surface-container-low", "surface-container"];
    const PAIRS = ["primary", "secondary", "tertiary", "error", "primary-container", "error-container"];
    for (const [theme, tokens] of [["light", lightTokens()], ["dark", darkTokens()]] as const) {
      const color = (name: string) => tokens.get(`--color-${name}`)!;
      for (const text of TEXT) {
        for (const surface of SURFACES) {
          expect(contrast(color(text), color(surface)), `${theme} ${text} on ${surface}`).toBeGreaterThanOrEqual(4.5);
        }
      }
      for (const base of PAIRS) {
        expect(contrast(color(`on-${base}`), color(base)), `${theme} on-${base} on ${base}`).toBeGreaterThanOrEqual(4.5);
      }
      for (const surface of ["background", "surface-container-low"]) {
        expect(contrast(color("outline"), color(surface)), `${theme} outline on ${surface}`).toBeGreaterThanOrEqual(3);
      }
    }
  });
});
