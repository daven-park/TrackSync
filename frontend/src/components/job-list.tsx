"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { API_URL } from "@/lib/auth";

const JOB_STATUSES = ["queued", "downloading", "extracting_audio", "segmenting", "done", "partial", "failed"] as const;
type JobStatus = (typeof JOB_STATUSES)[number];

type JobSummary = {
  jobId: number;
  title: string | null;
  platform: "youtube" | "upload" | null;
  status: JobStatus;
  progress: { done: number; total: number } | null;
  durationSeconds: number | null;
  createdAt: string;
};

type JobListBody = { total: number; jobs: JobSummary[] };

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function isJobSummary(value: unknown): value is JobSummary {
  return (
    isRecord(value) &&
    typeof value.jobId === "number" &&
    (value.title === null || typeof value.title === "string") &&
    (value.platform === null || value.platform === "youtube" || value.platform === "upload") &&
    JOB_STATUSES.some((status) => status === value.status) &&
    (value.progress === null ||
      (isRecord(value.progress) && typeof value.progress.done === "number" && typeof value.progress.total === "number")) &&
    (value.durationSeconds === null || typeof value.durationSeconds === "number") &&
    typeof value.createdAt === "string"
  );
}

// Narrows the GET /jobs body (CONTRIBUTING.md 3.1: no unchecked `as` on API responses).
function isJobListBody(body: unknown): body is JobListBody {
  return isRecord(body) && typeof body.total === "number" && Array.isArray(body.jobs) && body.jobs.every(isJobSummary);
}

const REFRESH_MS = 5000;

const PLATFORM_LABELS = { youtube: "YouTube", upload: "파일" } as const;

const FINISHED_STATUSES = {
  done: { label: "완료", className: "text-tertiary" },
  partial: { label: "부분 완료", className: "text-secondary" },
  failed: { label: "실패", className: "text-error" },
} as const;
type FinishedStatus = keyof typeof FINISHED_STATUSES;

function isFinished(status: JobStatus): status is FinishedStatus {
  return status in FINISHED_STATUSES;
}

const pad = (n: number) => String(n).padStart(2, "0");

function formatCreated(iso: string): string {
  const date = new Date(iso); // an ISO string with Z: shown in the viewer's local time
  return `${date.getFullYear()}.${pad(date.getMonth() + 1)}.${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function formatDuration(seconds: number | null): string {
  if (seconds === null) return "—";
  const minutes = Math.floor(seconds / 60);
  return minutes >= 60 ? `${Math.floor(minutes / 60)}시간 ${minutes % 60}분` : `${minutes}분`;
}

function StatusCell({ job }: { job: JobSummary }) {
  if (isFinished(job.status)) {
    const { label, className } = FINISHED_STATUSES[job.status];
    return <span className={className}>{label}</span>;
  }
  if (!job.progress) return <span className="text-on-surface-variant">대기 중</span>;
  const { done, total } = job.progress;
  return (
    <div className="flex flex-col gap-1">
      <span className="text-primary">
        분석 중 {done}/{total}
      </span>
      <div
        role="progressbar"
        aria-label="분석 진행"
        aria-valuemin={0}
        aria-valuenow={done}
        aria-valuemax={total}
        className="h-1.5 w-full overflow-hidden rounded-full bg-surface-container-highest"
      >
        <div className="h-full bg-primary" style={{ width: `${(done / total) * 100}%` }} />
      </div>
    </div>
  );
}

export function JobList() {
  const router = useRouter();
  const [list, setList] = useState<JobListBody | null>(null);

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    // Each answer decides whether to ask again, so the loop ends by itself once every job is finished.
    async function load() {
      const res = await fetch(`${API_URL}/jobs`, { credentials: "include" });
      const body: unknown = await res.json();
      if (cancelled || !isJobListBody(body)) return;
      setList(body);
      if (!body.jobs.every((job) => isFinished(job.status))) timer = setTimeout(load, REFRESH_MS);
    }
    void load();

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, []);

  return (
    <section aria-label="최근 작업" className="flex flex-col gap-3 break-keep">
      {list === null ? (
        <p className="text-on-surface-variant">작업 목록을 불러오는 중</p>
      ) : (
        <>
          <div className="flex items-baseline justify-between gap-2">
            <h2 className="text-xl font-bold text-on-surface">최근 작업</h2>
            <span className="text-on-surface-variant">총 {list.total}건</span>
          </div>
          <div className="divide-y divide-outline-variant rounded-2xl border border-outline-variant bg-surface-container-low">
            {list.jobs.map((job) => (
              <div
                key={job.jobId}
                role="link"
                tabIndex={0}
                onClick={() => router.push(`/jobs/${job.jobId}`)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") router.push(`/jobs/${job.jobId}`);
                }}
                className="flex cursor-pointer flex-col gap-2 p-4 hover:bg-surface-container focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary md:grid md:grid-cols-[minmax(0,1fr)_6rem_11rem_8rem] md:items-center md:gap-4"
              >
                <div className="min-w-0">
                  <p className="font-semibold break-words text-on-surface">{job.title ?? "제목 없음"}</p>
                  <p className="text-sm text-on-surface-variant">{formatCreated(job.createdAt)}</p>
                </div>
                <div className="flex flex-wrap items-center gap-x-4 gap-y-1 md:contents">
                  <div>
                    {job.platform && (
                      <span className="rounded-md border border-outline-variant bg-surface-container px-2 py-0.5 text-sm text-on-surface-variant">
                        {PLATFORM_LABELS[job.platform]}
                      </span>
                    )}
                  </div>
                  <StatusCell job={job} />
                  <span className="text-on-surface-variant">{formatDuration(job.durationSeconds)}</span>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  );
}
