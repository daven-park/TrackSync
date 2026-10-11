import { formatDateTime, formatDuration } from "@/lib/format";
import { JOB_STATUS, type JobStatus } from "@/lib/job-status";
import { CopyButton } from "./copy-button";
import { type Platform, PlatformBadge } from "./platform-badge";

type Props = {
  title: string | null;
  platform: Platform | null;
  durationSeconds: number | null;
  status: JobStatus;
  finishedAt: string | null; // set only for done and partial jobs: when the analysis finished
  trackCount: number;
  singingSeconds: number; // the sum of the track lengths that have an end time; 0 hides it
  commentText: string; // the tracklist as a YouTube comment (lib/export.ts), what "타임스탬프 복사" copies
};

export function ResultHeader({ title, platform, durationSeconds, status, finishedAt, trackCount, singingSeconds, commentText }: Props) {
  const { label, className } = JOB_STATUS[status];
  return (
    <section
      aria-label="작업 요약"
      className="flex flex-col gap-2 rounded-2xl border border-outline-variant bg-surface-container-low p-4 break-keep"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h1 className="text-2xl font-bold break-words text-on-surface">{title ?? "제목 없음"}</h1>
        <CopyButton
          text={commentText}
          label="타임스탬프 복사"
          className="rounded-lg border border-outline px-3 py-1.5 font-semibold text-primary hover:bg-surface-container disabled:opacity-50 disabled:hover:bg-transparent"
        />
      </div>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        {platform && <PlatformBadge platform={platform} />}
        <span className={`font-semibold ${className}`}>{label}</span>
        {durationSeconds !== null && (
          <span className="font-mono text-on-surface-variant">{formatDuration(durationSeconds)}</span>
        )}
        <span className="font-mono text-on-surface-variant">총 {trackCount}곡</span>
        {singingSeconds > 0 && (
          <span className="font-mono text-on-surface-variant">총 가창시간 {formatDuration(singingSeconds)}</span>
        )}
        {finishedAt && (
          <span className="font-mono text-on-surface-variant">분석 완료 {formatDateTime(finishedAt)}</span>
        )}
      </div>
    </section>
  );
}
