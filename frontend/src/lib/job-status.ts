import { isRecord } from "./guards";

export const JOB_STATUSES = ["recording", "queued", "downloading", "extracting_audio", "segmenting", "done", "partial", "failed"] as const;
export type JobStatus = (typeof JOB_STATUSES)[number];

// The one status vocabulary on screen (specs/011 R7). The backend's `progressText` uses the same words
// (`_STATUS_TEXT` in api/routers/jobs.py): change them together.
export const JOB_STATUS: Record<JobStatus, { label: string; className: string }> = {
  recording: { label: "녹화 중", className: "text-error" },
  queued: { label: "대기 중", className: "text-on-surface-variant" },
  downloading: { label: "다운로드 중", className: "text-secondary" },
  extracting_audio: { label: "오디오 추출 중", className: "text-secondary" },
  segmenting: { label: "분석 중", className: "text-secondary" },
  done: { label: "완료", className: "text-tertiary" },
  partial: { label: "부분 완료", className: "text-warning" },
  failed: { label: "실패", className: "text-error" },
};

export type ChunkProgress = { done: number; total: number };

export function isChunkProgress(value: unknown): value is ChunkProgress {
  return isRecord(value) && typeof value.done === "number" && typeof value.total === "number";
}

export function isJobStatus(value: unknown): value is JobStatus {
  return JOB_STATUSES.some((status) => status === value);
}

export function isFinished(status: JobStatus): boolean {
  return status === "done" || status === "partial" || status === "failed";
}
