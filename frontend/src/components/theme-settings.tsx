"use client";

import { Moon, Palette, Sun } from "lucide-react";
import { chooseTheme, THEMES, useTheme } from "@/lib/theme";
import { CARD, FOCUS, ICON } from "./ui";

export function ThemeSettings() {
  const theme = useTheme();
  return (
    <section aria-label="화면 테마" className={`${CARD} flex flex-col gap-4 p-4 md:p-6`}>
      <h2 className="flex items-center gap-2 text-lg font-semibold">
        <Palette className="size-5 shrink-0 text-secondary" aria-hidden="true" />
        화면 테마
      </h2>
      <p className="text-sm text-on-surface-variant">처음에는 기기 설정을 따라요. 고르면 이 브라우저에 기억해요.</p>
      <div role="radiogroup" aria-label="화면 테마" className="flex gap-1 rounded-lg bg-surface-container p-1">
        {THEMES.map((value) => {
          const Icon = value === "light" ? Sun : Moon;
          return (
            <button
              key={value}
              type="button"
              role="radio"
              aria-checked={theme === value}
              className={`inline-flex flex-1 items-center justify-center gap-2 rounded-lg px-3 py-2 text-on-surface-variant hover:text-on-surface aria-checked:bg-primary-container aria-checked:font-semibold aria-checked:text-on-primary-container ${FOCUS}`}
              onClick={() => chooseTheme(value)}
            >
              <Icon className={ICON} aria-hidden="true" />
              {value === "light" ? "라이트" : "다크"}
            </button>
          );
        })}
      </div>
    </section>
  );
}
