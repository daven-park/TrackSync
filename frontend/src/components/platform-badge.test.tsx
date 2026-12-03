import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { isPlatform, PlatformBadge } from "./platform-badge";

describe("PlatformBadge", () => {
  it("labels YouTube and file platforms", () => {
    const { rerender } = render(<PlatformBadge platform="youtube" />);
    expect(screen.getByText("YouTube")).toBeInTheDocument();

    rerender(<PlatformBadge platform="upload" />);
    expect(screen.getByText("파일")).toBeInTheDocument();

    expect(isPlatform("youtube")).toBe(true);
    expect(isPlatform("upload")).toBe(true);
    expect(isPlatform("twitch")).toBe(false);
  });

  it("draws the badge as a bordered pill", () => {
    render(<PlatformBadge platform="youtube" />);

    expect(screen.getByText("YouTube")).toHaveClass(
      "rounded-full",
      "border",
      "border-outline-variant",
      "text-xs",
      "text-on-surface-variant",
    );
  });
});
