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
  const active = steps.findIndex((step) => !step.done);
  const chunks = status === "segmenting" && progress && progress.total > 0 ? progress : null;
  const bar = chunks ?? { done: steps.filter((step) => step.done).length, total: steps.length };
  const percent = bar.total ? (bar.done / bar.total) * 100 : 0;
  const label = chunks ? `${Math.floor((100 * chunks.done) / chunks.total)}%` : `${active + 1} / ${steps.length}단계`;
  return (
    <section aria-label="진행 상황" className={`flex flex-col gap-4 ${CARD} p-4 break-keep`}>
      <div role="status" className="flex items-center justify-between gap-3 font-semibold">
        <span className="text-on-surface">{progressText}</span>
        {active >= 0 && <span className="shrink-0 text-sm tabular-nums text-secondary">{label}</span>}
      </div>
      <div
        role="progressbar"
        aria-label="분석 진행"
        aria-valuemin={0}
        aria-valuenow={bar.done}
        aria-valuemax={bar.total}
        aria-valuetext={active >= 0 ? label : undefined}
        className="flex h-1.5 w-full overflow-hidden rounded-full bg-surface-container-high"
      >
        <div className="h-full bg-secondary motion-safe:transition-[width] motion-safe:duration-500" style={{ width: `${percent}%` }} />
        {!chunks && (
          <div aria-hidden="true" className="flex-1 overflow-hidden">
            <div className="h-full w-1/3 rounded-full bg-secondary/60 motion-safe:animate-job-sweep motion-reduce:hidden" />
          </div>
        )}
      </div>
      <ol className="flex flex-col gap-2">
        {steps.map((step, index) => {
          const current = index === active;
          const color = current ? "font-semibold text-secondary" : step.done ? "text-on-surface" : "text-on-surface-variant";
          return (
            <li key={step.label} aria-current={current ? "step" : undefined} className={`flex items-center gap-2 ${color}`}>
              <span role="img" aria-label={current ? "진행 중" : step.done ? "완료" : "대기"} className={current ? "relative grid size-4 place-items-center after:absolute after:size-1.5 after:rounded-full after:bg-current motion-safe:after:animate-pulse" : step.done ? "text-tertiary" : ""}>
                {step.done ? "✓" : "○"}
              </span>
              {step.label}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
