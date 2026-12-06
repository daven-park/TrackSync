"use client";

import { useEffect, useRef, useState } from "react";
import { CircleCheck, type LucideIcon } from "lucide-react";
import { copyText } from "@/lib/clipboard";
import { ICON } from "./ui";

type Props = { text: string; label: string; className: string; icon?: LucideIcon };

const NOTICE_MS = 2000;

// A button that copies `text` and says so for two seconds. The preview and the result header both use it (specs/014).
export function CopyButton({ text, label, className, icon: Icon }: Props) {
  const [result, setResult] = useState<"copied" | "failed" | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);

  async function copy() {
    const ok = await copyText(text);
    clearTimeout(timer.current);
    setResult(ok ? "copied" : "failed");
    // A failure stays until the next try: the user needs it to know to copy by hand.
    if (ok) timer.current = setTimeout(() => setResult(null), NOTICE_MS);
  }

  return (
    <div className="flex flex-wrap items-center gap-3">
      <button type="button" onClick={copy} disabled={text === ""} className={className}>
        {Icon && <Icon aria-hidden="true" className={ICON} />}
        {label}
      </button>
      {result === "copied" && (
        <span role="status" className="fixed bottom-6 left-1/2 z-50 inline-flex -translate-x-1/2 items-center gap-2 rounded-full border border-outline-variant bg-surface-container-highest px-4 py-2 text-sm font-semibold text-on-surface shadow-lg">
          <CircleCheck aria-hidden="true" className="size-4 shrink-0 text-tertiary" />
          클립보드에 복사했어요
        </span>
      )}
      {result === "failed" && (
        <span role="alert" className="text-error">
          복사하지 못했어요. 텍스트를 직접 선택해 복사해 주세요
        </span>
      )}
    </div>
  );
}
