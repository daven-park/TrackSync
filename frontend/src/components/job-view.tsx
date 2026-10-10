"use client";

import { useEffect, useState } from "react";
import { API_URL } from "@/lib/auth";
import { isRecord } from "@/lib/guards";
import { isFinished, isJobStatus, type JobStatus } from "@/lib/job-status";
import { JobProgress } from "./job-progress";
import { isPlatform, type Platform } from "./platform-badge";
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

export function JobView({ jobId }: { jobId: number }) {
  const [body, setBody] = useState<unknown>(null);
  const [timeline, setTimeline] = useState<unknown>(null);

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    // Each answer decides whether to ask again, so the loop ends by itself once the job is finished.
    async function poll() {
      const res = await fetch(`${API_URL}/jobs/${jobId}`, { credentials: "include" });
      const next: unknown = await res.json();
      if (cancelled) return;
      setBody(next);
      if (isJobStatusBody(next) && !isFinished(next.status)) timer = setTimeout(poll, POLL_MS);
    }
    void poll();
    void fetch(`${API_URL}/timeline/${jobId}`, { credentials: "include" })
      .then((res) => res.json())
      .then(setTimeline);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [jobId]);

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-6 p-4 break-keep md:p-8">
      {isTimeline(timeline) && isJobStatusBody(body) && (
        <ResultHeader
          title={timeline.sourceTitle}
          platform={timeline.platform}
          durationSeconds={timeline.durationSeconds}
          status={body.status}
          finishedAt={hasResult(body.status) ? body.updatedAt : null}
        />
      )}
      {body === null && <p className="text-on-surface-variant">불러오는 중</p>}
      {isJobStatusBody(body) && <JobProgress progressText={body.progressText} steps={body.steps} />}
    </main>
  );
}
