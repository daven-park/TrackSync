import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { TrackPlayIndicator } from "./track-play-indicator";
import { ICON } from "./ui";

it.each(["idle", "playing", "buffering", "paused"] as const)("draws the %s tile", (state) => {
  const { container } = render(<TrackPlayIndicator state={state} />);
  const tile = container.firstElementChild;
  expect(tile).toHaveAttribute("data-state", state);
  expect(tile).toHaveAttribute("aria-hidden", "true");
  expect(tile).toHaveClass("grid size-10 shrink-0 place-items-center rounded-lg");
  expect(tile).toHaveClass(
    state === "idle" ? "bg-surface-container text-on-surface-variant" : "bg-primary-container text-on-primary-container",
  );
  const icon = container.querySelector("svg");
  expect(icon).toHaveClass(ICON);
  if (state === "idle" || state === "paused") {
    expect(icon).toHaveClass("lucide-play");
    expect(screen.queryByTestId("equalizer")).toBeNull();
    return;
  }

  expect(icon).toHaveClass("lucide-pause hidden group-hover:block group-focus-visible:block [@media(hover:none)]:block");
  const equalizer = screen.getByTestId("equalizer");
  expect(equalizer).toHaveClass("group-hover:hidden group-focus-visible:hidden [@media(hover:none)]:hidden");
  expect(equalizer.children).toHaveLength(3);
  ["40%", "100%", "65%"].forEach((height, index) => {
    const bar = equalizer.children[index];
    expect(bar).toHaveClass("origin-bottom bg-current animate-equalizer motion-reduce:animate-none");
    expect(bar).toHaveStyle({ height, animationDelay: `${index * 150}ms` });
    expect(bar.classList.contains("[animation-play-state:paused]")).toBe(state === "buffering");
  });
});
