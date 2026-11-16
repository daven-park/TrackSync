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
