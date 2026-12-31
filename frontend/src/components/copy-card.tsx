"use client";

import type { JSX } from "react";
import { Copy, Plus } from "lucide-react";
import { COMMENT_FORMATS, type CommentFormat, type ExportInput } from "@/lib/export";
import { CommentPreview } from "./comment-preview";
import { CopyButton } from "./copy-button";
import { ShareCard } from "./share-card";
import { ExportButtons } from "./export-buttons";
import { BUTTON_OUTLINE_SM, BUTTON_PRIMARY_LG, CARD, FOCUS, ICON } from "./ui";

export function CopyCard({ jobId, text, input, onAddTrack, format, onFormatChange, includeSuggestions, onIncludeSuggestionsChange }: {
  jobId: number;
  text: string;
  input: ExportInput;
  onAddTrack: () => void;
  format: CommentFormat;
  onFormatChange: (format: CommentFormat) => void;
  includeSuggestions: boolean;
  onIncludeSuggestionsChange: (value: boolean) => void;
}): JSX.Element {
  return (
    <section aria-label="유튜브 댓글용 타임스탬프" className={`${CARD} @container flex flex-col gap-4 p-4 md:p-6`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-lg font-semibold text-on-surface">
          <span aria-hidden="true" className="size-2 shrink-0 rounded-full bg-secondary" />
          유튜브 댓글용 타임스탬프
        </h2>
        <select
          aria-label="댓글 형식"
          value={format}
          className={`h-9 rounded-lg border border-outline-variant bg-surface-container-lowest px-2 text-sm text-on-surface ${FOCUS}`}
          onChange={(event) => {
            const selected = COMMENT_FORMATS.find((f) => f.value === event.target.value);
            if (selected) onFormatChange(selected.value);
          }}
        >
          {COMMENT_FORMATS.map(({ value, label }) => <option key={value} value={value}>{label}</option>)}
        </select>
      </div>
      <label className="flex w-fit cursor-pointer items-center gap-2 text-sm text-on-surface">
        <input type="checkbox" className={`accent-secondary ${FOCUS}`} checked={includeSuggestions}
          onChange={(event) => onIncludeSuggestionsChange(event.target.checked)} />
        추천 곡 포함
      </label>
      <CommentPreview text={text} />
      <CopyButton text={text} label="전체 복사" className={BUTTON_PRIMARY_LG} icon={Copy} />
      <div className="grid grid-cols-3 gap-2 [&>div>button]:px-1 [&>button]:px-1 @max-[19rem]:[&>div>button>svg]:hidden @max-[19rem]:[&>button>svg]:hidden">
        <ExportButtons input={input} format={format} includeSuggestions={includeSuggestions} />
        <ShareCard key={jobId} jobId={jobId} />
        <button type="button" className={`${BUTTON_OUTLINE_SM} col-span-full`} onClick={onAddTrack}>
          <Plus aria-hidden="true" className={ICON} />
          직접 곡 추가
        </button>
      </div>
    </section>
  );
}
