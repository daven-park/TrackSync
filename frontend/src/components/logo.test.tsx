import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { contrast, darkTokens, lightTokens } from "@/test-utils/color-tokens";
import { Logo } from "./logo";

// Surfaces the logo is drawn on: the sidebar / mobile header and the login intro panel, and the page itself.
const HOST_SURFACES = ["--color-surface-container-low", "--color-background"];

describe("Logo", () => {
  it("outlines the logo mark with the outline token and shows the TrackSync name", () => {
    render(<Logo />);

    const mark = screen.getByAltText("TrackSync");
    expect(mark).toHaveAttribute("src", "/logo.svg");
    expect(mark).toHaveClass("ring-1", "ring-outline");
    expect(screen.getByText("TrackSync")).toHaveClass("text-lg", "font-bold", "tracking-tight");
  });

  it("keeps the logo outline at 3:1 contrast against its surfaces in light and dark", () => {
    render(<Logo />);
    const ringToken = [...screen.getByAltText("TrackSync").classList]
      .map((name) => /^ring-(?!\d)(.+)$/.exec(name)?.[1])
      .find(Boolean);
    const outline = `--color-${ringToken}`;
    const themes = { light: lightTokens(), dark: darkTokens() };

    for (const [theme, tokens] of Object.entries(themes)) {
      for (const surface of HOST_SURFACES) {
        const ratio = contrast(tokens.get(outline)!, tokens.get(surface)!);
        expect(ratio, `${theme}: ${outline} on ${surface}`).toBeGreaterThanOrEqual(3);
      }
    }
  });
});
