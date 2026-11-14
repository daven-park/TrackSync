import { formatDateTime, formatDuration } from "@/lib/format";
import { JOB_STATUS, type JobStatus } from "@/lib/job-status";
import { CopyButton } from "./copy-button";
import { type Platform, PlatformBadge } from "./platform-badge";
import { isHttpsUrl, Thumbnail } from "./thumbnail";

type Props = {
  title: string | null;
  platform: Platform | null;
  thumbnailUrl: string | null; // specs/028. Hidden entirely (no placeholder) when null or not https://
  channelName: string | null; // specs/028. Hidden entirely when null
  durationSeconds: number | null;
  status: JobStatus;
  finishedAt: string | null; // set only for done and partial jobs: when the analysis finished
  trackCount: number;
  untitledCount: number; // how many of those tracks still have no song name; 0 hides it
  singingSeconds: number; // the sum of the track lengths that have an end time; 0 hides it
  commentText: string; // the tracklist as a YouTube comment (lib/export.ts), what "타임스탬프 복사" copies
};

export function ResultHeader({
  title,
  platform,
  thumbnailUrl,
  channelName,
  durationSeconds,
  status,
  finishedAt,
  trackCount,
  untitledCount,
  singingSeconds,
  commentText,
}: Props) {
  const { label, className } = JOB_STATUS[status];
  return (
    <section
      aria-label="작업 요약"
      className="flex flex-col gap-4 rounded-2xl border border-outline-variant bg-surface-container-low p-4 break-keep md:flex-row"
    >
      {isHttpsUrl(thumbnailUrl) && <Thumbnail url={thumbnailUrl} alt="영상 썸네일" width={120} height={68} />}
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <h1 className="text-2xl font-bold break-words text-on-surface">{title ?? "제목 없음"}</h1>
          <CopyButton
            text={commentText}
            label="타임스탬프 복사"
            className="rounded-lg border border-outline px-3 py-1.5 font-semibold text-primary hover:bg-surface-container disabled:opacity-50 disabled:hover:bg-transparent"
          />
        </div>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 tabular-nums">
          {platform && <PlatformBadge platform={platform} />}
          {channelName && <span className="text-on-surface-variant">{channelName}</span>}
          <span className={`font-semibold ${className}`}>{label}</span>
          {durationSeconds !== null && (
            <span className="text-on-surface-variant">{formatDuration(durationSeconds)}</span>
          )}
          <span className="text-on-surface-variant">총 {trackCount}곡</span>
          {untitledCount > 0 && <span className="text-on-surface-variant">곡명 미정 {untitledCount}개</span>}
          {singingSeconds > 0 && (
            <span className="text-on-surface-variant">총 가창시간 {formatDuration(singingSeconds)}</span>
          )}
          {finishedAt && (
            <span className="text-on-surface-variant">분석 완료 {formatDateTime(finishedAt)}</span>
          )}
        </div>
      </div>
    </section>
  );
}
