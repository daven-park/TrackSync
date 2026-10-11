"use client";

import { useEffect, useRef, useState } from "react";
import { copyText } from "@/lib/clipboard";

type Props = { text: string; label: string; className: string };

const NOTICE_MS = 2000;

// A button that copies `text` and says so for two seconds. The preview and the result header both use it (specs/014).
export function CopyButton({ text, label, className }: Props) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);

  async function copy() {
    await copyText(text);
    setCopied(true);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setCopied(false), NOTICE_MS);
  }

  return (
    <div className="flex flex-wrap items-center gap-3">
      <button type="button" onClick={copy} className={className}>
        {label}
      </button>
      {copied && (
        <span role="status" className="text-tertiary">
          클립보드에 복사했어요
        </span>
      )}
    </div>
  );
}
