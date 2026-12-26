"use client";

import { Moon, Sun } from "lucide-react";
import { chooseTheme, currentTheme, useTheme } from "@/lib/theme";
import { BUTTON_OUTLINE_SM, ICON } from "./ui";

export function ThemeToggle() {
  const theme = useTheme();
  const label = theme === null ? "테마 전환" : theme === "dark" ? "라이트 모드로 전환" : "다크 모드로 전환";
  const Icon = theme === "dark" ? Sun : Moon;

  return (
    <button
      type="button"
      className={`${BUTTON_OUTLINE_SM} px-2`}
      aria-label={label}
      title={label}
      onClick={() => chooseTheme(currentTheme() === "dark" ? "light" : "dark")}
    >
      <Icon className={ICON} aria-hidden="true" />
    </button>
  );
}
