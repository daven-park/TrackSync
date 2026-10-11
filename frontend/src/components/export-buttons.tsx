"use client";

import { type ExportInput, exportFileName, formatComment, toCsv } from "@/lib/export";

const BUTTON = "rounded-lg border border-outline px-3 py-1.5 font-semibold text-on-surface hover:bg-surface-container disabled:opacity-50 disabled:hover:bg-transparent";

// Hands `content` to the browser as a file: a Blob behind an object URL, saved by clicking a temporary link.
function download(content: string, fileName: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(url);
}

export function ExportButtons({ input }: { input: ExportInput }) {
  const comment = formatComment(input);
  return (
    <div className="flex flex-wrap gap-3">
      <button
        type="button"
        className={BUTTON}
        disabled={comment === ""}
        onClick={() => download(comment, exportFileName(input.sourceTitle, "txt"), "text/plain;charset=utf-8")}
      >
        TXT 받기
      </button>
      <button
        type="button"
        className={BUTTON}
        disabled={input.tracks.length === 0}
        onClick={() => download(toCsv(input), exportFileName(input.sourceTitle, "csv"), "text/csv;charset=utf-8")}
      >
        CSV 받기
      </button>
    </div>
  );
}
