import { afterEach, expect, it, vi } from "vitest";
import { chooseTheme, currentTheme, readStoredTheme, THEMES, THEME_INIT_SCRIPT, THEME_STORAGE_KEY } from "./theme";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
  document.documentElement.removeAttribute("data-theme");
});

function blocked(): never {
  throw new Error("blocked");
}

it("reads only light or dark from storage and treats failures as no choice", () => {
  expect(THEME_STORAGE_KEY).toBe("tracksync-theme");
  expect(THEMES).toEqual(["light", "dark"]);
  expect(readStoredTheme()).toBeNull();
  for (const value of THEMES) {
    chooseTheme(value);
    expect(readStoredTheme()).toBe(value);
  }
  localStorage.setItem(THEME_STORAGE_KEY, "blue");
  expect(readStoredTheme()).toBeNull();
  vi.spyOn(Storage.prototype, "getItem").mockImplementation(blocked);
  expect(readStoredTheme()).toBeNull();
});

it("applies the chosen theme even when storage refuses the write", () => {
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(blocked);
  expect(() => chooseTheme("dark")).not.toThrow();
  expect(document.documentElement.dataset.theme).toBe("dark");
});

it("follows the OS until a theme is stored", () => {
  expect(currentTheme()).toBe("light");
  const media = { matches: false };
  vi.stubGlobal("matchMedia", vi.fn().mockReturnValue(media));
  expect(currentTheme()).toBe("light");
  expect(window.matchMedia).toHaveBeenCalledWith("(prefers-color-scheme: dark)");
  media.matches = true;
  expect(currentTheme()).toBe("dark");
  chooseTheme("light");
  expect(currentTheme()).toBe("light");
});

it("sets data-theme before React only for a stored light or dark", () => {
  expect(THEME_INIT_SCRIPT).not.toMatch(/=>|\blet\b|\bconst\b/);
  const run = new Function(THEME_INIT_SCRIPT);
  const html = document.documentElement;
  run();
  expect(html).not.toHaveAttribute("data-theme");
  for (const value of THEMES) {
    localStorage.setItem(THEME_STORAGE_KEY, value);
    run();
    expect(html.dataset.theme).toBe(value);
    html.removeAttribute("data-theme");
  }
  localStorage.setItem(THEME_STORAGE_KEY, "blue");
  run();
  expect(html).not.toHaveAttribute("data-theme");
  vi.spyOn(Storage.prototype, "getItem").mockImplementation(blocked);
  expect(() => run()).not.toThrow();
  expect(html).not.toHaveAttribute("data-theme");
});
