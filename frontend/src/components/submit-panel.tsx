"use client";

import { useState } from "react";

type Mode = "youtube" | "file";

const TABS: { mode: Mode; label: string }[] = [
  { mode: "youtube", label: "YouTube 링크" },
  { mode: "file", label: "파일 업로드" },
];

export function SubmitPanel() {
  const [mode, setMode] = useState<Mode>("youtube");

  return (
    <section className="flex flex-col gap-4 rounded-2xl border border-outline-variant bg-surface-container-low p-4 break-keep md:p-6">
      <div role="tablist" className="flex gap-2 rounded-lg bg-surface-container p-1">
        {TABS.map((tab) => (
          <button
            key={tab.mode}
            type="button"
            role="tab"
            aria-selected={mode === tab.mode}
            onClick={() => setMode(tab.mode)}
            className="flex-1 rounded-md px-3 py-2 text-on-surface-variant aria-selected:bg-primary aria-selected:text-on-primary"
          >
            {tab.label}
          </button>
        ))}
      </div>
      <div role="tabpanel" className="flex flex-col gap-4">
        {mode === "youtube" ? (
          <input
            type="url"
            aria-label="YouTube 링크"
            placeholder="https://www.youtube.com/watch?v=…"
            className="w-full rounded-lg border border-outline bg-surface-container-lowest px-3 py-2 text-on-surface"
          />
        ) : (
          <div
            role="group"
            aria-label="파일을 여기에 끌어다 놓으세요"
            className="flex min-h-32 items-center justify-center rounded-lg border border-dashed border-outline p-4 text-center text-on-surface-variant"
          >
            파일을 여기에 끌어다 놓으세요
          </div>
        )}
      </div>
    </section>
  );
}
