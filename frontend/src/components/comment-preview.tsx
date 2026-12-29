export function CommentPreview({ text }: { text: string }) {
  if (!text) return null;

  return (
    <pre
      aria-label="댓글 미리보기"
      className="max-h-48 overflow-y-auto font-mono text-sm leading-relaxed whitespace-pre-wrap text-on-surface [overflow-wrap:anywhere]"
    >
      {text}
    </pre>
  );
}
