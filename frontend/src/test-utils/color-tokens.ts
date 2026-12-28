// Helpers for the tests that read src/app/globals.css (specs/030): the theme blocks and their color tokens.
import { readFileSync } from "node:fs";
import { join } from "node:path";

export const globalsCss = readFileSync(join(__dirname, "../app/globals.css"), "utf8");

// Body of the first `{ ... }` block found after the anchors, searched in order (no nested braces inside it).
export function blockAfter(css: string, ...anchors: string[]): string {
  let from = 0;
  for (const anchor of anchors) {
    const at = css.indexOf(anchor, from);
    if (at === -1) throw new Error(`globals.css has no "${anchor}"`);
    from = at;
  }
  const open = css.indexOf("{", from);
  return css.slice(open + 1, css.indexOf("}", open));
}

// `--color-x: #rrggbb` pairs of a block, keyed by token name.
export function tokenValues(block: string): Map<string, string> {
  return new Map([...block.matchAll(/(--color-[a-z-]+)\s*:\s*(#[0-9a-f]{6})/gi)].map((m) => [m[1], m[2]]));
}

export const lightTokens = () => tokenValues(blockAfter(globalsCss, "@theme static"));
export const darkTokens = () =>
  tokenValues(blockAfter(globalsCss, "@media (prefers-color-scheme: dark)", ":root"));

export const forcedDarkTokens = () => tokenValues(blockAfter(globalsCss, ':root[data-theme="dark"]'));

// Hue in degrees (0-360) and HSL saturation (0-1) of `#rrggbb`.
export function hueAndSaturation(hex: string): { hue: number; saturation: number } {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const delta = max - min;
  if (delta === 0) return { hue: 0, saturation: 0 };
  const lightness = (max + min) / 2;
  const saturation = delta / (1 - Math.abs(2 * lightness - 1));
  const sector = max === r ? ((g - b) / delta + 6) % 6 : max === g ? (b - r) / delta + 2 : (r - g) / delta + 4;
  return { hue: sector * 60, saturation };
}

// WCAG 2.x relative luminance and contrast ratio.
function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}
