"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type JSX, type ReactNode, useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, Info, RefreshCw } from "lucide-react";
import { API_URL } from "@/lib/auth";
import { formatDateTime, formatDuration, formatElapsed } from "@/lib/format";
import { isRecord } from "@/lib/guards";
import { type ChunkProgress, isChunkProgress, isFinished, isJobStatus, JOB_STATUS, type JobStatus } from "@/lib/job-status";
import { formatTimestamp } from "@/lib/timecode";
import { isPlatform, type Platform, PlatformBadge } from "./platform-badge";
import { Thumbnail } from "./thumbnail";
import { BUTTON_OUTLINE_SM, CARD, ICON, LINK } from "./ui";

const EMPTY_NOTE = "rounded-xl border border-dashed border-outline-variant bg-surface-container-low p-6 text-center text-on-surface-variant";

type JobSummary = {
  jobId: number;
  title: string | null;
  platform: Platform | null;
  thumbnailUrl: string | null;
  status: JobStatus;
  progress: ChunkProgress | null;
  trackCount: number;
  durationSeconds: number | null;
  createdAt: string;
  updatedAt: string;
};

type JobListBody = { total: number; jobs: JobSummary[] };

function isJobSummary(value: unknown): value is JobSummary {
  return (
    isRecord(value) &&
    typeof value.jobId === "number" &&
    (value.title === null || typeof value.title === "string") &&
    (value.platform === null || isPlatform(value.platform)) &&
    (value.thumbnailUrl === null || typeof value.thumbnailUrl === "string") &&
    isJobStatus(value.status) &&
    (value.progress === null || isChunkProgress(value.progress)) &&
    typeof value.trackCount === "number" &&
    (value.durationSeconds === null || typeof value.durationSeconds === "number") &&
    typeof value.createdAt === "string" &&
    typeof value.updatedAt === "string"
  );
}

// Narrows the GET /jobs body (CONTRIBUTING.md 3.1: no unchecked `as` on API responses).
function isJobListBody(body: unknown): body is JobListBody {
  return isRecord(body) && typeof body.total === "number" && Array.isArray(body.jobs) && body.jobs.every(isJobSummary);
}

const REFRESH_MS = 5000;

type View = { state: "loading" | "signedOut" | "failed" } | { state: "ready"; list: JobListBody };

function isRefreshing(view: View): boolean {
  return view.state === "ready" && !view.list.jobs.every((job) => isFinished(job.status));
}

// 401 and anything unusable (non-2xx, a wrong-shaped body, a network error) each get their own state.
async function fetchView(limit: number, offset: number): Promise<View> {
  try {
    const res = await fetch(`${API_URL}/jobs?limit=${limit}&offset=${offset}`, { credentials: "include" });
    if (res.status === 401) return { state: "signedOut" };
    const body: unknown = res.ok ? await res.json() : null;
    return isJobListBody(body) ? { state: "ready", list: body } : { state: "failed" };
  } catch {
    return { state: "failed" };
  }
}

// The status word with its dot (the label stays: colour alone never carries the status).
function StatusText({ className, children }: { className: string; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      <span aria-hidden="true" className="size-2 shrink-0 rounded-full bg-current" />
      {children}
    </span>
  );
}

// The status word, with the track count after it for a finished job (specs/013 R9), or the chunk count and bar
// while segmenting with progress (specs/011 R9).
function StatusCell({ job }: { job: JobSummary }) {
  const { label, className } = JOB_STATUS[job.status];
  if (job.status === "done" || job.status === "partial") {
    return (
      <StatusText className={className}>
        {label} · {job.trackCount}곡
      </StatusText>
    );
  }
  if (job.status !== "segmenting" || !job.progress) return <StatusText className={className}>{label}</StatusText>;
  const { done, total } = job.progress;
  return (
    <div className="flex flex-col gap-1">
      <StatusText className={className}>
        {label} {done}/{total}
      </StatusText>
      <div
        role="progressbar"
        aria-label="분석 진행"
        aria-valuemin={0}
        aria-valuenow={done}
        aria-valuemax={total}
        className="h-1.5 w-full overflow-hidden rounded-full bg-surface-container-high"
      >
        <div className="h-full bg-secondary" style={{ width: `${(done / total) * 100}%` }} />
      </div>
    </div>
  );
}

export function JobList({ variant = "recent" }: { variant?: "recent" | "all" }): JSX.Element {
  const router = useRouter();
  const [view, setView] = useState<View>({ state: "loading" });
  const [page, setPage] = useState(1);
  const limit = variant === "recent" ? 5 : 20;
  const offset = variant === "recent" ? 0 : (page - 1) * 20;
  const pages = view.state === "ready" ? Math.max(1, Math.ceil(view.list.total / 20)) : 1;

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    // Each answer decides whether to ask again, so the loop ends by itself once every job is finished.
    async function load() {
      const next = await fetchView(limit, offset);
      if (cancelled) return;
      setView(next);
      if (isRefreshing(next)) {
        timer = setTimeout(load, REFRESH_MS);
      }
    }
    void load();

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [limit, offset]);

  return (
    <section aria-label={variant === "recent" ? "최근 작업" : "전체 작업"} className="flex flex-col gap-3 break-keep">
      {view.state === "loading" && <p className="text-on-surface-variant">작업 목록을 불러오는 중</p>}
      {view.state === "failed" && <p className="text-error">작업 목록을 불러오지 못했어요</p>}
      {view.state === "signedOut" && (
        <p className={EMPTY_NOTE}>
          로그인하면 최근 작업이 여기에 보여요{" "}
          <Link href="/login" className={LINK}>
            로그인하기
          </Link>
        </p>
      )}
      {view.state === "ready" && view.list.jobs.length === 0 && (
        <p className={EMPTY_NOTE}>아직 분석한 영상이 없어요</p>
      )}
      {view.state === "ready" && view.list.jobs.length > 0 && (
        <>
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <div className="flex items-baseline gap-3">
              {variant === "recent" && <h2 className="text-xl font-semibold text-on-surface">최근 작업</h2>}
              <span className="rounded-full border border-outline-variant px-2.5 py-0.5 text-sm text-on-surface-variant">총 {view.list.total}건</span>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              {isRefreshing(view) && (
                <span className="inline-flex items-center gap-1.5 text-sm text-on-surface-variant">
                  <RefreshCw aria-hidden="true" className="size-3.5 shrink-0 text-secondary" />{" "}
                  5초마다 자동 갱신
                </span>
              )}
              {variant === "recent" && <Link href="/jobs" className={`${LINK} inline-flex items-center gap-1`}>
                전체 기록
                <ChevronRight aria-hidden="true" className={ICON} />
              </Link>}
            </div>
          </div>
          <div className={`${CARD} @container overflow-hidden`}>
            <div
              aria-hidden="true"
              className="hidden @5xl:grid @5xl:grid-cols-[7rem_minmax(0,1fr)_6rem_11rem_8rem_6rem] @5xl:gap-4 border-b border-outline-variant bg-surface-container-low px-4 py-2 text-xs font-semibold text-on-surface-variant"
            >
              <span />
              <span>영상 정보</span>
              <span>플랫폼</span>
              <span>분석 상태</span>
              <span>길이 / 걸린 시간</span>
              <span />
            </div>
            <div className="divide-y divide-outline-variant">
              {view.list.jobs.map((job) => (
                <div
                  key={job.jobId}
                  role="link"
                  tabIndex={0}
                  onClick={() => router.push(`/jobs/${job.jobId}`)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") router.push(`/jobs/${job.jobId}`);
                  }}
                  className="flex flex-col cursor-pointer gap-3 p-4 hover:bg-surface-container-low focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-secondary @sm:flex-row @sm:items-start @5xl:grid @5xl:grid-cols-[7rem_minmax(0,1fr)_6rem_11rem_8rem_6rem] @5xl:items-center @5xl:gap-4"
                >
                  <div className="relative w-full shrink-0 @sm:w-28">
                    <Thumbnail fluid url={job.thumbnailUrl} alt="" width={112} height={63} />
                    {job.durationSeconds !== null && (
                      <span className="absolute right-1 bottom-1 rounded px-1 font-mono text-xs tabular-nums bg-surface-container-lowest/90 text-on-surface">
                        {formatTimestamp(job.durationSeconds, job.durationSeconds >= 3600)}
                      </span>
                    )}
                  </div>
                  <div className="flex min-w-0 flex-1 flex-col gap-2 @5xl:contents">
                    <div className="min-w-0">
                      <p
                        className="line-clamp-2 font-semibold [overflow-wrap:anywhere] text-on-surface"
                        title={job.title ?? "제목 없음"}
                      >
                        {job.title ?? "제목 없음"}
                      </p>
                      <p className="text-sm text-on-surface-variant">{formatDateTime(job.createdAt)} · <span className="font-mono">#{job.jobId}</span></p>
                    </div>
                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 @5xl:contents">
                      <div>
                        {job.platform && <PlatformBadge platform={job.platform} />}
                      </div>
                      <StatusCell job={job} />
                      <div className="flex flex-col gap-0.5">
                        <span className="text-on-surface-variant">{formatDuration(job.durationSeconds)}</span>
                        {(job.status === "done" || job.status === "partial") && (
                          <span className="text-xs text-on-surface-variant">
                            걸린 시간 {formatElapsed((Date.parse(job.updatedAt) - Date.parse(job.createdAt)) / 1000)}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                  <span aria-hidden="true" className="hidden @5xl:inline text-sm font-semibold text-secondary">결과 보기 →</span>
                </div>
              ))}
            </div>
            <p className="flex items-start gap-2 border-t border-outline-variant bg-surface-container-low px-4 py-3 text-sm text-on-surface-variant">
              <Info aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
              <span>결과는 <code className="font-mono">00:14:32 아티스트 - 곡명</code> 형식으로 복사할 수 있어요</span>
            </p>
          </div>
          {variant === "all" && (
            <nav aria-label="페이지" className="flex items-center justify-center gap-3">
              <button type="button" className={BUTTON_OUTLINE_SM} disabled={page === 1} onClick={() => {
                setView({ state: "loading" });
                setPage(page - 1);
              }}>
                <ChevronLeft aria-hidden="true" className={ICON} />
                이전
              </button>
              <span className="text-sm tabular-nums text-on-surface-variant">{page} / {pages} 페이지</span>
              <button type="button" className={BUTTON_OUTLINE_SM} disabled={page === pages} onClick={() => {
                setView({ state: "loading" });
                setPage(page + 1);
              }}>
                다음
                <ChevronRight aria-hidden="true" className={ICON} />
              </button>
            </nav>
          )}
        </>
      )}
    </section>
  );
}
