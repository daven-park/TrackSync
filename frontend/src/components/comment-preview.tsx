import { CopyButton } from "./copy-button";

type Props = { text: string };

// The tracklist as it will look in a YouTube comment (specs/014).
export function CommentPreview({ text }: Props) {
  return (
    <section aria-label="유튜브 댓글용 타임스탬프" className="flex flex-col gap-3">
      <h3 className="text-lg font-bold text-on-surface">유튜브 댓글용 타임스탬프</h3>
      <p className="text-on-surface-variant">유튜브 댓글에 붙여넣으면 시각이 재생 링크로 바뀌어요</p>
      {text === "" ? (
        <p className="rounded-xl border border-dashed border-outline-variant p-3 text-on-surface-variant">
          곡명이 있는 트랙을 추가하면 여기에 댓글 형식으로 보여요
        </p>
      ) : (
        <pre
          aria-label="댓글 미리보기"
          className="overflow-x-auto rounded-xl border border-outline-variant bg-surface-container-lowest p-3 font-mono tabular-nums break-words whitespace-pre-wrap text-on-surface"
        >
          {text}
        </pre>
      )}
      <CopyButton
        text={text}
        label="전체 복사"
        className="self-start rounded-lg bg-primary px-4 py-2 font-semibold text-on-primary hover:bg-primary-container disabled:opacity-50 disabled:hover:bg-primary"
      />
    </section>
  );
}
