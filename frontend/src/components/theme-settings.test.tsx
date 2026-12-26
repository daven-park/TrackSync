import { act, fireEvent, render, screen } from "@testing-library/react";
import { renderToString } from "react-dom/server";
import { afterEach, expect, it, vi } from "vitest";
import { ThemeToggle } from "./theme-toggle";
import { ThemeSettings } from "./theme-settings";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
  document.documentElement.removeAttribute("data-theme");
});

it("shows the current theme and stores the chosen one", () => {
  vi.stubGlobal("fetch", vi.fn());
  expect(renderToString(<ThemeSettings />).match(/aria-checked="false"/g)).toHaveLength(2);
  render(<ThemeSettings />);
  expect(screen.getByRole("region", { name: "화면 테마" })).toBeVisible();
  expect(screen.getByRole("heading", { name: "화면 테마" })).toBeVisible();
  expect(screen.getByRole("radiogroup", { name: "화면 테마" })).toBeVisible();
  const light = screen.getByRole("radio", { name: "라이트" });
  const dark = screen.getByRole("radio", { name: "다크" });
  expect(light).toBeChecked();
  for (const option of [light, dark]) {
    expect(option).toBeEnabled();
    expect(option).toHaveClass("focus-visible:outline-secondary", "aria-checked:bg-primary-container");
  }
  fireEvent.click(dark);
  expect(dark).toBeChecked();
  expect(light).not.toBeChecked();
  expect(document.documentElement.dataset.theme).toBe("dark");
  expect(localStorage.getItem("tracksync-theme")).toBe("dark");
  expect(fetch).not.toHaveBeenCalled();
});

it("stays in sync with the top bar toggle and other tabs", () => {
  render(<><ThemeToggle /><ThemeSettings /></>);
  const toggle = screen.getByRole("button", { name: "다크 모드로 전환" });
  fireEvent.click(toggle);
  expect(screen.getByRole("radio", { name: "다크" })).toBeChecked();
  for (const value of ["light", "dark"]) {
    localStorage.setItem("tracksync-theme", value);
    act(() => {
      window.dispatchEvent(new StorageEvent("storage", { key: "tracksync-theme", newValue: value }));
    });
    expect(screen.getByRole("radio", { name: value === "light" ? "라이트" : "다크" })).toBeChecked();
    expect(toggle).toHaveAccessibleName(value === "light" ? "다크 모드로 전환" : "라이트 모드로 전환");
  }
});
