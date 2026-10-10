// @vitest-environment node
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(join(__dirname, "globals.css"), "utf8");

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

// Body of the first `{ ... }` block found after the anchors, searched in order (no nested braces inside it).
function blockAfter(...anchors: string[]): string {
  let from = 0;
  for (const anchor of anchors) {
    const at = css.indexOf(anchor, from);
    if (at === -1) throw new Error(`globals.css has no "${anchor}"`);
    from = at;
  }
  const open = css.indexOf("{", from);
  return css.slice(open + 1, css.indexOf("}", open));
}

function colorTokens(block: string): string[] {
  return [...block.matchAll(/(--color-[a-z-]+)\s*:/g)].map((m) => m[1]).sort();
}

describe("globals.css color tokens", () => {
  const light = colorTokens(blockAfter("@theme static"));
  const dark = colorTokens(blockAfter("@media (prefers-color-scheme: dark)", ":root"));

  it("defines the same --color-* names in the light and dark blocks", () => {
    expect(dark).toEqual(light);
  });

  it("defines every required token", () => {
    expect(light).toEqual(expect.arrayContaining(REQUIRED_TOKENS));
  });
});
