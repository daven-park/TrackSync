"use client";

import type { JSX } from "react";
import { Copy, Plus } from "lucide-react";
import type { ExportInput } from "@/lib/export";
import { CopyButton } from "./copy-button";
import { ExportButtons } from "./export-buttons";
import { BUTTON_OUTLINE_SM, BUTTON_PRIMARY_LG, CARD, ICON } from "./ui";

export function CopyCard({ text, input, onAddTrack }: { text: string; input: ExportInput; onAddTrack: () => void }): JSX.Element {
  return (
    <section aria-label="유튜브 댓글용 타임스탬프" className={`${CARD} flex flex-col gap-4 p-4 md:p-6`}>
      <h2 className="flex items-center gap-2 text-lg font-semibold text-on-surface">
        <span aria-hidden="true" className="size-2 shrink-0 rounded-full bg-secondary" />
        유튜브 댓글용 타임스탬프
      </h2>
      <p className="text-sm text-on-surface-variant">유튜브 댓글에 붙여넣으면 시각이 재생 링크로 바뀌어요</p>
      <CopyButton text={text} label="전체 복사" className={BUTTON_PRIMARY_LG} icon={Copy} />
      <div className="flex flex-wrap gap-2">
        <ExportButtons input={input} />
        <button type="button" className={BUTTON_OUTLINE_SM} onClick={onAddTrack}>
          <Plus aria-hidden="true" className={ICON} />
          직접 곡 추가
        </button>
      </div>
    </section>
  );
}
