import { Lightbulb, MessageSquareText } from "lucide-react";
import { CARD } from "./ui";

type Props = { text: string };

// The tracklist as it will look in a YouTube comment (specs/014).
export function CommentPreview({ text }: Props) {
  return (
    <section aria-label="유튜브 댓글 미리보기" className={`${CARD} flex flex-col gap-3 p-4 md:p-6`}>
      <h3 className="flex items-center gap-2 text-lg font-semibold text-on-surface">
        <MessageSquareText aria-hidden="true" className="size-5 shrink-0 text-secondary" />
        유튜브 댓글 미리보기
      </h3>
      {text === "" ? (
        <p className="rounded-xl border border-dashed border-outline-variant p-4 text-on-surface-variant">
          곡명이 있는 트랙을 추가하면 여기에 댓글 형식으로 보여요
        </p>
      ) : (
        <pre
          aria-label="댓글 미리보기"
          className="overflow-x-auto rounded-xl border border-outline-variant bg-surface-container-low p-4 font-mono text-sm tabular-nums break-words whitespace-pre-wrap text-on-surface"
        >
          {text}
        </pre>
      )}
      <p className="flex items-start gap-2 text-sm text-on-surface-variant">
        <Lightbulb aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
        <span>유튜브 댓글에 붙여넣으면 시각이 재생 링크로 바뀌어요</span>
      </p>
    </section>
  );
}
