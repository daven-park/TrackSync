import Link from "next/link";
import type { ChunkProgress, JobStatus } from "@/lib/job-status";
import { CARD, LINK } from "./ui";

type Props = {
  status: JobStatus;
  progressText: string;
  steps: { label: string; done: boolean }[];
  progress: ChunkProgress | null;
};

// While segmenting the bar counts chunks; before that no chunk exists, so it counts finished steps (specs/024).
export function JobProgress({ status, progressText, steps, progress }: Props) {
  if (status === "recording") {
    return (
      <div role="status" className="flex flex-col gap-2 rounded-xl border border-outline-variant bg-surface-container-low p-4 text-sm">
        <span className="inline-flex items-center gap-2 font-medium text-on-surface">
          <span aria-hidden className="size-2 rounded-full bg-error animate-pulse" />
          실시간으로 녹화하고 있어요
        </span>
        <p className="text-on-surface-variant">방송이 끝나거나 모니터를 중지하면 이 화면에서 분석이 이어져요.</p>
        <Link href="/monitor" className={LINK}>모니터 보기</Link>
      </div>
    );
  }
  const bar =
    status === "segmenting" && progress ? progress : { done: steps.filter((step) => step.done).length, total: steps.length };
  return (
    <section
      aria-label="진행 상황"
      className={`flex flex-col gap-4 ${CARD} p-4 break-keep`}
    >
      <p className="font-semibold text-on-surface">{progressText}</p>
      <div
        role="progressbar"
        aria-label="분석 진행"
        aria-valuemin={0}
        aria-valuenow={bar.done}
        aria-valuemax={bar.total}
        className="h-1.5 w-full overflow-hidden rounded-full bg-surface-container-high"
      >
        <div className="h-full bg-secondary" style={{ width: `${(bar.done / bar.total) * 100}%` }} />
      </div>
      <ol className="flex flex-col gap-2">
        {steps.map((step) => (
          <li key={step.label} className={`flex items-center gap-2 ${step.done ? "text-on-surface" : "text-on-surface-variant"}`}>
            <span role="img" aria-label={step.done ? "완료" : "대기"} className={step.done ? "text-tertiary" : ""}>
              {step.done ? "✓" : "○"}
            </span>
            {step.label}
          </li>
        ))}
      </ol>
    </section>
  );
}
