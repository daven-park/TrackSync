import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Logo } from "./logo";

describe("Logo", () => {
  it("outlines the logo mark with the outline token and shows the TrackSync name", () => {
    render(<Logo />);

    const mark = screen.getByAltText("TrackSync");
    expect(mark).toHaveAttribute("src", "/logo.svg");
    expect(mark).toHaveClass("ring-1", "ring-outline");
    expect(screen.getByText("TrackSync")).toBeInTheDocument();
  });
});
