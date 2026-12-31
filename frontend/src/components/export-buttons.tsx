"use client";

import { type CommentFormat, type ExportInput, exportFileName, formatComment, toCsv } from "@/lib/export";
import { Download } from "lucide-react";
import { BUTTON_OUTLINE_SM, ICON } from "./ui";

// Hands `content` to the browser as a file: a Blob behind an object URL, saved by clicking a temporary link.
function download(content: string, fileName: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(url);
}

export function ExportButtons({ input, format, includeSuggestions = false }: { input: ExportInput; format?: CommentFormat; includeSuggestions?: boolean }) {
  const comment = formatComment(input, format, { includeSuggestions });
  return (
    <div className="contents">
      <button
        type="button"
        className={BUTTON_OUTLINE_SM}
        disabled={comment === ""}
        onClick={() => download(comment, exportFileName(input.sourceTitle, "txt"), "text/plain;charset=utf-8")}
      >
        <Download aria-hidden="true" className={ICON} />
        TXT 받기
      </button>
      <button
        type="button"
        className={BUTTON_OUTLINE_SM}
        disabled={input.tracks.length === 0}
        onClick={() => download(toCsv(input), exportFileName(input.sourceTitle, "csv"), "text/csv;charset=utf-8")}
      >
        <Download aria-hidden="true" className={ICON} />
        CSV 받기
      </button>
    </div>
  );
}
