"use client";

import { useEffect, useRef, useState } from "react";
import { copyText } from "@/lib/clipboard";

type Props = { text: string; label: string; className: string };

const NOTICE_MS = 2000;

// A button that copies `text` and says so for two seconds. The preview and the result header both use it (specs/014).
export function CopyButton({ text, label, className }: Props) {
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
        {label}
      </button>
      {result === "copied" && (
        <span role="status" className="text-tertiary">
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
