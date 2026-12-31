"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { API_URL } from "@/lib/auth";
import { formatComment } from "@/lib/export";
import { isRecord } from "@/lib/guards";
import { type ChunkProgress, isChunkProgress, isFinished, isJobStatus, type JobStatus } from "@/lib/job-status";
import { isLoudness, isSegmentList, type Segment } from "@/lib/segments";
import { isTrackList, singingSeconds, type Track } from "@/lib/tracks";
import { videoIdFromUrl } from "@/lib/youtube";
import { JobProgress } from "./job-progress";
import { isPlatform, type Platform } from "./platform-badge";
import { ResultArea } from "./result-area";
import { ResultHeader } from "./result-header";
import { CARD, LINK } from "./ui";

type Step = { label: string; done: boolean };
type JobStatusBody = {
  status: JobStatus;
  progressText: string;
  steps: Step[];
  progress: ChunkProgress | null;
  updatedAt: string;
};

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
    (body.progress === null || isChunkProgress(body.progress)) &&
    typeof body.updatedAt === "string"
  );
}

type Timeline = {
  loudness: number[] | null;
  segments: Segment[];
  tracks: Track[];
  sourceTitle: string | null;
  sourceUrl: string | null;
  platform: Platform | null;
  thumbnailUrl: string | null;
  channelName: string | null;
  durationSeconds: number | null;
};

// Narrows the GET /timeline/{id} body to the fields this screen reads.
function isTimeline(body: unknown): body is Timeline {
  return (
    isRecord(body) &&
    isSegmentList(body.segments) &&
    isTrackList(body.tracks) &&
    (body.sourceTitle === null || typeof body.sourceTitle === "string") &&
    (body.sourceUrl === null || typeof body.sourceUrl === "string") &&
    (body.platform === null || isPlatform(body.platform)) &&
    (body.thumbnailUrl === null || typeof body.thumbnailUrl === "string") &&
    (body.channelName === null || typeof body.channelName === "string") &&
    (body.durationSeconds === null || typeof body.durationSeconds === "number") &&
    (body.loudness === undefined || body.loudness === null || isLoudness(body.loudness))
  );
}

const POLL_MS = 4000;
const MAX_FAILURES = 3;

const hasResult = (status: JobStatus) => status === "done" || status === "partial";

// What replaces the page when a request cannot give the job's data.
const PROBLEMS = {
  failed: { message: "작업 상태를 불러오지 못했어요", link: null },
  notFound: { message: "작업을 찾을 수 없어요", link: { href: "/", label: "홈으로" } },
  signedOut: { message: "로그인이 필요해요", link: { href: "/login", label: "로그인하기" } },
} as const;
type Problem = keyof typeof PROBLEMS;

type Fetched<T> = { kind: "ok"; body: T } | { kind: Problem };

// One GET, classified: 401 and 404 each get their own state, and anything else unusable
// (non-2xx, a wrong-shaped body, a network error) is "failed".
async function fetchBody<T>(path: string, guard: (body: unknown) => body is T): Promise<Fetched<T>> {
  try {
    const res = await fetch(`${API_URL}${path}`, { credentials: "include" });
    if (res.status === 401) return { kind: "signedOut" };
    if (res.status === 404) return { kind: "notFound" };
    const body: unknown = res.ok ? await res.json() : null;
    return guard(body) ? { kind: "ok", body } : { kind: "failed" };
  } catch {
    return { kind: "failed" };
  }
}

export function JobView({ jobId }: { jobId: number }) {
  const [job, setJob] = useState<JobStatusBody | null>(null);
  const [timeline, setTimeline] = useState<Timeline | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);

  useEffect(() => {
    let over = false; // unmounted, or a request failed: nothing more is requested or shown
    let timer: ReturnType<typeof setTimeout> | undefined;
    let timelineTimer: ReturnType<typeof setTimeout> | undefined;
    let jobFailures = 0;
    let timelineFailures = 0;
    let sawRunning = false;

    function stop() {
      over = true;
      clearTimeout(timer);
      clearTimeout(timelineTimer);
    }

    function fail(kind: Problem) {
      stop();
      setProblem(kind);
    }

    async function loadTimeline() {
      clearTimeout(timelineTimer);
      const next = await fetchBody(`/timeline/${jobId}`, isTimeline);
      if (over) return;
      if (next.kind === "ok") {
        timelineFailures = 0;
        setTimeline({ ...next.body, loudness: next.body.loudness ?? null });
        return;
      }
      if (next.kind === "failed" && ++timelineFailures < MAX_FAILURES) {
        timelineTimer = setTimeout(loadTimeline, POLL_MS);
      } else {
        fail(next.kind);
      }
    }

    // Each answer decides whether to ask again, so the loop ends by itself once the job is finished.
    async function poll() {
      const next = await fetchBody(`/jobs/${jobId}`, isJobStatusBody);
      if (over) return;
      if (next.kind !== "ok") {
        if (next.kind === "failed" && ++jobFailures < MAX_FAILURES) {
          timer = setTimeout(poll, POLL_MS);
        } else {
          fail(next.kind);
        }
        return;
      }
      jobFailures = 0;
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

  const notice = problem && PROBLEMS[problem];
  const content = problem === null ? { job, timeline } : null;

  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 p-4 break-keep md:p-8">
      {notice && (
        <div className={`flex flex-col items-start gap-3 ${CARD} p-4`}>
          <p className={problem === "failed" ? "text-error" : "text-on-surface"}>{notice.message}</p>
          {notice.link && (
            <Link href={notice.link.href} className={LINK}>
              {notice.link.label}
            </Link>
          )}
        </div>
      )}
      {content?.timeline && content.job && (
        <ResultHeader
          title={content.timeline.sourceTitle}
          platform={content.timeline.platform}
          thumbnailUrl={content.timeline.thumbnailUrl}
          channelName={content.timeline.channelName}
          durationSeconds={content.timeline.durationSeconds}
          status={content.job.status}
          finishedAt={hasResult(content.job.status) ? content.job.updatedAt : null}
          trackCount={content.timeline.tracks.filter((track) => track.kind === "song").length}
          untitledCount={content.timeline.tracks.filter((track) => track.title === null).length}
          singingSeconds={singingSeconds(content.timeline.tracks)}
          commentText={formatComment(content.timeline, "standard", { includeSuggestions: true })}
        />
      )}
      {content && content.job === null && <p className="text-on-surface-variant">불러오는 중</p>}
      {content?.job && !isFinished(content.job.status) && (
        <JobProgress
          status={content.job.status}
          progressText={content.job.progressText}
          steps={content.job.steps}
          progress={content.job.progress}
        />
      )}
      {content?.job?.status === "partial" && (
        <p className="rounded-xl border border-outline-variant bg-surface-container-low p-4 text-on-surface-variant">
          일부 구간을 처리하지 못했어요. 나머지 결과는 그대로 쓸 수 있어요
        </p>
      )}
      {content?.job?.status === "failed" && (
        <div className={`flex flex-col items-start gap-3 ${CARD} p-4`}>
          <p className="text-error">분석에 실패했어요. 다른 링크나 파일로 다시 시도해 주세요</p>
          <Link href="/" className={LINK}>
            홈으로
          </Link>
        </div>
      )}
      {content?.job && content.timeline && hasResult(content.job.status) && (
        <ResultArea
          jobId={jobId}
          tracks={content.timeline.tracks}
          segments={content.timeline.segments}
          loudness={content.timeline.loudness}
          durationSeconds={content.timeline.durationSeconds}
          sourceTitle={content.timeline.sourceTitle}
          videoId={videoIdFromUrl(content.timeline.sourceUrl)}
          onChange={(tracks) => setTimeline((current) => current && { ...current, tracks })}
        />
      )}
    </main>
  );
}
