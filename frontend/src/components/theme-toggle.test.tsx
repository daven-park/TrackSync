import { act, fireEvent, render, screen } from "@testing-library/react";
import { renderToString } from "react-dom/server";
import { afterEach, expect, it, vi } from "vitest";
import { ThemeToggle } from "./theme-toggle";
import { BUTTON_OUTLINE_SM } from "./ui";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
  document.documentElement.removeAttribute("data-theme");
});

it("switches to the opposite theme and names the next action", () => {
  expect(renderToString(<ThemeToggle />)).toContain('aria-label="테마 전환"');
  render(<ThemeToggle />);
  const button = screen.getByRole("button", { name: "다크 모드로 전환" });
  expect(button).toHaveClass(...BUTTON_OUTLINE_SM.split(" "), "px-2", "focus-visible:outline-secondary");
  expect(button).toHaveAttribute("title", "다크 모드로 전환");
  expect(button.querySelector("svg")).toHaveClass("lucide-moon");
  fireEvent.click(button);
  expect(document.documentElement.dataset.theme).toBe("dark");
  expect(localStorage.getItem("tracksync-theme")).toBe("dark");
  expect(button).toHaveAccessibleName("라이트 모드로 전환");
  expect(button).toHaveAttribute("title", "라이트 모드로 전환");
  expect(button.querySelector("svg")).toHaveClass("lucide-sun");
  fireEvent.click(button);
  expect(document.documentElement.dataset.theme).toBe("light");
  expect(localStorage.getItem("tracksync-theme")).toBe("light");
});

it("follows the OS only until a theme is chosen", () => {
  const media = Object.assign(new EventTarget(), { matches: false });
  vi.stubGlobal("matchMedia", () => media);
  for (const stored of [false, true]) {
    media.matches = false;
    if (stored) localStorage.setItem("tracksync-theme", "light");
    const { unmount } = render(<ThemeToggle />);
    media.matches = true;
    act(() => { media.dispatchEvent(new Event("change")); });
    expect(screen.getByRole("button")).toHaveAccessibleName(stored ? "다크 모드로 전환" : "라이트 모드로 전환");
    unmount();
  }
});
