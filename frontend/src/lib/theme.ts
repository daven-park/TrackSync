import { useSyncExternalStore } from "react";
import { THEME_STORAGE_KEY } from "./theme-init";

export { THEME_INIT_SCRIPT, THEME_STORAGE_KEY } from "./theme-init";

export type Theme = "light" | "dark";
export const THEMES: readonly Theme[] = ["light", "dark"];
const listeners = new Set<() => void>();

export function isTheme(value: unknown): value is Theme {
  return value === "light" || value === "dark";
}

export function readStoredTheme(): Theme | null {
  try {
    const value = localStorage.getItem(THEME_STORAGE_KEY);
    return isTheme(value) ? value : null;
  } catch {
    return null;
  }
}

export function chooseTheme(theme: Theme): void {
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // Storage can be blocked while the current document still accepts a theme.
  }
  listeners.forEach((notify) => notify());
}

const DARK_QUERY = "(prefers-color-scheme: dark)";

export function systemTheme(): Theme {
  return typeof window.matchMedia === "function" && window.matchMedia(DARK_QUERY).matches ? "dark" : "light";
}

export function currentTheme(): Theme {
  return readStoredTheme() ?? systemTheme();
}

export function subscribeTheme(onChange: () => void): () => void {
  const media = window.matchMedia?.(DARK_QUERY);
  function onStorage(event: StorageEvent) {
    if (event.key === THEME_STORAGE_KEY && isTheme(event.newValue)) {
      document.documentElement.dataset.theme = event.newValue;
      onChange();
    }
  }

  listeners.add(onChange);
  media?.addEventListener("change", onChange);
  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(onChange);
    media?.removeEventListener("change", onChange);
    window.removeEventListener("storage", onStorage);
  };
}

export function useTheme(): Theme | null {
  return useSyncExternalStore(subscribeTheme, currentTheme, () => null);
}
