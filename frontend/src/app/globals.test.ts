// @vitest-environment node
import { describe, expect, it } from "vitest";
import {
  blockAfter,
  contrast,
  darkTokens,
  forcedDarkTokens,
  globalsCss,
  hueAndSaturation,
  lightTokens,
} from "@/test-utils/color-tokens";

// The required tokens listed in specs/006-app-shell/contract.md, plus `warning` (specs/075).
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
  "--color-warning",
  "--color-error",
  "--color-on-error",
  "--color-error-container",
  "--color-on-error-container",
];

function colorTokens(block: string): string[] {
  return [...block.matchAll(/(--color-[a-z-]+)\s*:/g)].map((m) => m[1]).sort();
}

it("defines the equalizer animation in the theme", () => {
  const theme = globalsCss.match(/@theme\s*\{([\s\S]*?)^\}/m)?.[1];
  expect(theme).toContain("--animate-equalizer: equalizer 0.9s ease-in-out infinite;");
  expect(theme).toContain("@keyframes equalizer");
  expect(theme).toMatch(/0%,\s*100%\s*\{\s*transform: scaleY\(0\.35\)/);
  expect(theme).toMatch(/50%\s*\{\s*transform: scaleY\(1\)/);
});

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

// specs/075 contract: the service theme. `surface` equals `background`, `on-background` equals `on-surface`.
const SERVICE = {
  light: {
    "--color-background": "#ffffff",
    "--color-surface": "#ffffff",
    "--color-on-background": "#0a0a0a",
    "--color-on-surface": "#0a0a0a",
    "--color-surface-container-lowest": "#ffffff",
    "--color-surface-container-low": "#fafafa",
    "--color-surface-container": "#f4f4f5",
    "--color-surface-container-high": "#e4e4e7",
    "--color-surface-container-highest": "#d4d4d8",
    "--color-on-surface-variant": "#52525b",
    "--color-outline": "#71717a",
    "--color-outline-variant": "#e4e4e7",
    "--color-primary": "#0a0a0a",
    "--color-on-primary": "#ffffff",
    "--color-primary-container": "#b3b9f4",
    "--color-on-primary-container": "#0a0a0a",
    "--color-secondary": "#454dba",
    "--color-on-secondary": "#ffffff",
    "--color-tertiary": "#15803d",
    "--color-on-tertiary": "#ffffff",
    "--color-warning": "#b45309",
    "--color-error": "#b91c1c",
    "--color-on-error": "#ffffff",
    "--color-error-container": "#fee2e2",
    "--color-on-error-container": "#7f1d1d",
  },
  dark: {
    "--color-background": "#000000",
    "--color-surface": "#000000",
    "--color-on-background": "#fafafa",
    "--color-on-surface": "#fafafa",
    "--color-surface-container-lowest": "#000000",
    "--color-surface-container-low": "#0a0a0a",
    "--color-surface-container": "#18181b",
    "--color-surface-container-high": "#27272a",
    "--color-surface-container-highest": "#3f3f46",
    "--color-on-surface-variant": "#a1a1aa",
    "--color-outline": "#71717a",
    "--color-outline-variant": "#27272a",
    "--color-primary": "#fafafa",
    "--color-on-primary": "#0a0a0a",
    "--color-primary-container": "#b3b9f4",
    "--color-on-primary-container": "#0a0a0a",
    "--color-secondary": "#b3b9f4",
    "--color-on-secondary": "#0a0a0a",
    "--color-tertiary": "#4ade80",
    "--color-on-tertiary": "#052e16",
    "--color-warning": "#fbbf24",
    "--color-error": "#f87171",
    "--color-on-error": "#450a0a",
    "--color-error-container": "#7f1d1d",
    "--color-on-error-container": "#fecaca",
  },
};

describe("service theme palette", () => {
  it("uses the service palette values in the light and dark blocks", () => {
    expect(Object.fromEntries(lightTokens())).toEqual(SERVICE.light);
    expect(Object.fromEntries(darkTokens())).toEqual(SERVICE.dark);
  });

  it("has no purple or indigo token", () => {
    const PURPLE_TO_INDIGO = [250, 320]; // the purple-to-indigo hues the 006 wireframe palette used; the accent #b3b9f4 (234.5deg) stays below it
    for (const [theme, tokens] of [["light", lightTokens()], ["dark", darkTokens()]] as const) {
      for (const [name, hex] of tokens) {
        const { hue, saturation } = hueAndSaturation(hex);
        const purple = saturation > 0.15 && hue >= PURPLE_TO_INDIGO[0] && hue <= PURPLE_TO_INDIGO[1];
        expect(purple, `${theme} ${name} ${hex}`).toBe(false);
      }
    }
  });

  it("keeps text tokens at 4.5:1 on their surfaces and outlines at 3:1", () => {
    const TEXT = ["on-surface", "on-surface-variant", "primary", "secondary", "tertiary", "warning", "error"];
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

it("applies the dark values under the OS query and under data-theme=dark, with color-scheme", () => {
  const os = blockAfter(globalsCss, "@media (prefers-color-scheme: dark)", ':root:not([data-theme="light"])');
  expect(os).toContain("color-scheme: dark");
  expect(blockAfter(globalsCss, ':root[data-theme="dark"]')).toContain("color-scheme: dark");
  expect(globalsCss).toMatch(/:root\s*\{\s*color-scheme:\s*light;?\s*\}/);
  expect(forcedDarkTokens().size).toBe(25);
  expect(Object.fromEntries(forcedDarkTokens())).toEqual(Object.fromEntries(darkTokens()));
  expect(Object.fromEntries(forcedDarkTokens())).toEqual(SERVICE.dark);
});
