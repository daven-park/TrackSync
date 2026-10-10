"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { API_URL } from "@/lib/auth";
import { isRecord } from "@/lib/guards";
import { isFinished, isJobStatus, type JobStatus } from "@/lib/job-status";
import { JobProgress } from "./job-progress";
import { isPlatform, type Platform } from "./platform-badge";
import { ResultArea } from "./result-area";
import { ResultHeader } from "./result-header";

type Step = { label: string; done: boolean };
type JobStatusBody = { status: JobStatus; progressText: string; steps: Step[]; updatedAt: string };

function isStep(value: unknown): value is Step {
  return isRecord(value) && typeof value.label === "string" && typeof value.done === "boolean";
}

// Narrows the GET /jobs/{id} body (CONTRIBUTING.md 3.1: no unchecked `as` on API responses).
function isJobStatusBody(body: unknown): body is JobStatusBody {
  return (
    isRecord(body) &&
    isJobStatus(body.status) &&
    typeof body.progressText === "string" &&
    Array.isArray(body.steps) &&
    body.steps.every(isStep) &&
    typeof body.updatedAt === "string"
  );
}

type Timeline = {
  segments: unknown[];
  sourceTitle: string | null;
  platform: Platform | null;
  durationSeconds: number | null;
};

// Narrows the GET /timeline/{id} body to the fields this screen reads.
function isTimeline(body: unknown): body is Timeline {
  return (
    isRecord(body) &&
    Array.isArray(body.segments) &&
    (body.sourceTitle === null || typeof body.sourceTitle === "string") &&
    (body.platform === null || isPlatform(body.platform)) &&
    (body.durationSeconds === null || typeof body.durationSeconds === "number")
  );
}

const POLL_MS = 4000;

const hasResult = (status: JobStatus) => status === "done" || status === "partial";

type Fetched<T> = { kind: "ok"; body: T } | { kind: "failed" };

// One GET, classified: anything unusable (non-2xx, a wrong-shaped body, a network error) is "failed".
async function fetchBody<T>(path: string, guard: (body: unknown) => body is T): Promise<Fetched<T>> {
  try {
    const res = await fetch(`${API_URL}${path}`, { credentials: "include" });
    const body: unknown = res.ok ? await res.json() : null;
    return guard(body) ? { kind: "ok", body } : { kind: "failed" };
  } catch {
    return { kind: "failed" };
  }
}

export function JobView({ jobId }: { jobId: number }) {
  const [job, setJob] = useState<JobStatusBody | null>(null);
  const [timeline, setTimeline] = useState<Timeline | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let over = false; // unmounted, or a request failed: nothing more is requested or shown
    let timer: ReturnType<typeof setTimeout> | undefined;
    let sawRunning = false;

    function stop() {
      over = true;
      clearTimeout(timer);
    }

    async function loadTimeline() {
      const next = await fetchBody(`/timeline/${jobId}`, isTimeline);
      if (over) return;
      if (next.kind === "ok") {
        setTimeline(next.body);
        return;
      }
      stop();
      setFailed(true);
    }

    // Each answer decides whether to ask again, so the loop ends by itself once the job is finished.
    async function poll() {
      const next = await fetchBody(`/jobs/${jobId}`, isJobStatusBody);
      if (over) return;
      if (next.kind !== "ok") {
        stop();
        setFailed(true);
        return;
      }
      setJob(next.body);
      if (!isFinished(next.body.status)) {
        sawRunning = true;
        timer = setTimeout(poll, POLL_MS);
      } else if (sawRunning && hasResult(next.body.status)) {
        void loadTimeline(); // the job just finished: the timeline now has its results
      }
    }
    void poll();
    void loadTimeline();

    return stop;
  }, [jobId]);

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-6 p-4 break-keep md:p-8">
      {failed && <p className="text-error">작업 상태를 불러오지 못했어요</p>}
      {!failed && timeline && job && (
        <ResultHeader
          title={timeline.sourceTitle}
          platform={timeline.platform}
          durationSeconds={timeline.durationSeconds}
          status={job.status}
          finishedAt={hasResult(job.status) ? job.updatedAt : null}
        />
      )}
      {!failed && job === null && <p className="text-on-surface-variant">불러오는 중</p>}
      {!failed && job && !isFinished(job.status) && <JobProgress progressText={job.progressText} steps={job.steps} />}
      {!failed && job?.status === "partial" && (
        <p className="rounded-xl border border-outline-variant bg-surface-container p-3 text-on-surface-variant">
          일부 구간을 처리하지 못했어요. 나머지 결과는 그대로 쓸 수 있어요
        </p>
      )}
      {!failed && job?.status === "failed" && (
        <div className="flex flex-col items-start gap-3 rounded-2xl border border-outline-variant bg-surface-container-low p-4">
          <p className="text-error">분석에 실패했어요. 다른 링크나 파일로 다시 시도해 주세요</p>
          <Link href="/" className="font-semibold text-primary underline">
            홈으로
          </Link>
        </div>
      )}
      {!failed && job && hasResult(job.status) && <ResultArea />}
    </main>
  );
}
