import { Clock, Copy, ListMusic, Mic } from "lucide-react";
import { formatTimestamp } from "@/lib/timecode";
import { formatDateTime, formatDuration } from "@/lib/format";
import { JOB_STATUS, type JobStatus } from "@/lib/job-status";
import { CopyButton } from "./copy-button";
import { type Platform, PlatformBadge } from "./platform-badge";
import { isHttpsUrl, Thumbnail } from "./thumbnail";
import { BUTTON_OUTLINE_SM, CARD, ICON } from "./ui";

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
      className={`${CARD} flex flex-col gap-4 p-4 md:flex-row md:items-center md:p-6 break-keep`}
    >
      {isHttpsUrl(thumbnailUrl) && (
        <div className="relative shrink-0 self-start">
          <Thumbnail url={thumbnailUrl} alt="영상 썸네일" width={160} height={90} />
          {durationSeconds !== null && (
            <span className="absolute right-1 bottom-1 rounded px-1 font-mono text-xs tabular-nums bg-surface-container-lowest/90 text-on-surface">
              {formatTimestamp(durationSeconds, durationSeconds >= 3600)}
            </span>
          )}
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
          {platform && <PlatformBadge platform={platform} />}
          {channelName && <span className="text-on-surface-variant">{channelName}</span>}
          <span className={`font-semibold ${className}`}>{label}</span>
          {finishedAt && (
            <span className="text-on-surface-variant">분석 완료 {formatDateTime(finishedAt)}</span>
          )}
        </div>
        <h1 className="text-xl font-bold tracking-tight break-words [overflow-wrap:anywhere] text-on-surface md:text-2xl">{title ?? "제목 없음"}</h1>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm tabular-nums text-on-surface-variant">
          <span className="inline-flex items-center gap-1.5"><ListMusic aria-hidden="true" className={ICON} />총 {trackCount}곡</span>
          {untitledCount > 0 && <span className="text-on-surface-variant">곡명 미확인 {untitledCount}개</span>}
          {singingSeconds > 0 && (
            <span className="inline-flex items-center gap-1.5"><Mic aria-hidden="true" className={ICON} />총 가창시간 {formatDuration(singingSeconds)}</span>
          )}
          {durationSeconds !== null && (
            <span className="inline-flex items-center gap-1.5"><Clock aria-hidden="true" className={ICON} />영상 길이 {formatDuration(durationSeconds)}</span>
          )}
        </div>
      </div>
      <div className="shrink-0">
        <CopyButton text={commentText} label="타임스탬프 복사" className={BUTTON_OUTLINE_SM} icon={Copy} />
      </div>
    </section>
  );
}
