import { readFileSync } from "node:fs";
import { join } from "node:path";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Logo } from "./logo";

const css = readFileSync(join(__dirname, "../app/globals.css"), "utf8");

// Token values (`--color-x: #rrggbb`) of the first `{ ... }` block after the anchor (no nested braces inside it).
function tokensAfter(anchor: string): Map<string, string> {
  const open = css.indexOf("{", css.indexOf(anchor));
  const block = css.slice(open + 1, css.indexOf("}", open));
  return new Map([...block.matchAll(/(--color-[a-z-]+)\s*:\s*(#[0-9a-f]{6})/gi)].map((m) => [m[1], m[2]]));
}

// WCAG 2.x relative luminance and contrast ratio.
function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

// Surfaces the logo is drawn on: the sidebar / mobile header and the login intro panel, and the page itself.
const HOST_SURFACES = ["--color-surface-container-low", "--color-background"];

describe("Logo", () => {
  it("outlines the logo mark with the outline token and shows the TrackSync name", () => {
    render(<Logo />);

    const mark = screen.getByAltText("TrackSync");
    expect(mark).toHaveAttribute("src", "/logo.svg");
    expect(mark).toHaveClass("ring-1", "ring-outline");
    expect(screen.getByText("TrackSync")).toBeInTheDocument();
  });

  it("keeps the logo outline at 3:1 contrast against its surfaces in light and dark", () => {
    render(<Logo />);
    const ringToken = [...screen.getByAltText("TrackSync").classList]
      .map((name) => /^ring-(?!\d)(.+)$/.exec(name)?.[1])
      .find(Boolean);
    const outline = `--color-${ringToken}`;
    const themes = {
      light: tokensAfter("@theme static"),
      dark: tokensAfter("@media (prefers-color-scheme: dark)"),
    };

    for (const [theme, tokens] of Object.entries(themes)) {
      for (const surface of HOST_SURFACES) {
        const ratio = contrast(tokens.get(outline)!, tokens.get(surface)!);
        expect(ratio, `${theme}: ${outline} on ${surface}`).toBeGreaterThanOrEqual(3);
      }
    }
  });
});
