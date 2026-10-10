import type { ChunkProgress, JobStatus } from "@/lib/job-status";

type Props = {
  status: JobStatus;
  progressText: string;
  steps: { label: string; done: boolean }[];
  progress: ChunkProgress | null;
};

// While segmenting the bar counts chunks; before that no chunk exists, so it counts finished steps (specs/024).
export function JobProgress({ status, progressText, steps, progress }: Props) {
  const bar =
    status === "segmenting" && progress ? progress : { done: steps.filter((step) => step.done).length, total: steps.length };
  return (
    <section
      aria-label="진행 상황"
      className="flex flex-col gap-4 rounded-2xl border border-outline-variant bg-surface-container-low p-4 break-keep"
    >
      <p className="font-semibold text-on-surface">{progressText}</p>
      <div
        role="progressbar"
        aria-label="분석 진행"
        aria-valuemin={0}
        aria-valuenow={bar.done}
        aria-valuemax={bar.total}
        className="h-1.5 w-full overflow-hidden rounded-full bg-surface-container-highest"
      >
        <div className="h-full bg-primary" style={{ width: `${(bar.done / bar.total) * 100}%` }} />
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
