"use client";

import { Square } from "lucide-react";
import { useEffect, useState } from "react";
import { stopMonitor, type Monitor } from "@/lib/monitors";
import { formatTimestamp } from "@/lib/timecode";
import { BUTTON_OUTLINE, CARD, ICON } from "./ui";

export function LiveMonitorCard({ monitor, onStopped }: { monitor: Monitor; onStopped: () => void }) {
  const [now, setNow] = useState(() => Date.now());
  const [sending, setSending] = useState(false);
  const [error, setError] = useState(false);
  const elapsed = Math.floor((now - Date.parse(monitor.startedAt)) / 1000);

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  async function stop() {
    setError(false);
    setSending(true);
    const stopped = await stopMonitor(monitor.jobId);
    setSending(false);
    if (stopped) onStopped();
    else setError(true);
  }

  return (
    <section aria-label="녹화 중인 모니터" className={`${CARD} flex flex-col gap-4 p-4 md:p-6`}>
      <div className="flex items-center justify-between gap-3">
        <span className="inline-flex items-center gap-2 rounded-full bg-error/10 px-3 py-1 text-sm font-semibold text-error">
          <span aria-hidden className="size-2 rounded-full bg-error animate-pulse" />
          녹화 중
        </span>
        <span className="font-mono text-sm tabular-nums text-on-surface">
          {formatTimestamp(elapsed, true)} / {formatTimestamp(monitor.maxSeconds, true)}
        </span>
      </div>
      <div className="min-w-0">
        <p className="truncate text-lg font-semibold">{monitor.title ?? "제목 없음"}</p>
        <p className="truncate text-sm text-on-surface-variant">{monitor.channelName}</p>
      </div>
      <div role="progressbar" aria-label="녹화 시간" aria-valuemin={0} aria-valuemax={monitor.maxSeconds}
        aria-valuenow={elapsed} className="h-2 rounded-full bg-surface-container">
        <div className="h-full rounded-full bg-secondary" style={{ width: `${elapsed / monitor.maxSeconds * 100}%` }} />
      </div>
      <dl className="grid grid-cols-2 gap-3 text-sm">
        <div className="rounded-lg bg-surface-container-low p-3">
          <dt className="text-on-surface-variant">감지한 노래 구간</dt>
          <dd className="text-2xl font-bold tabular-nums">{monitor.detectedSegments}개</dd>
        </div>
        <div className="rounded-lg bg-surface-container-low p-3">
          <dt className="text-on-surface-variant">마지막 감지</dt>
          <dd className="font-mono text-lg tabular-nums">
            {monitor.lastDetectedSeconds === null ? "아직 없음" : formatTimestamp(monitor.lastDetectedSeconds, true)}
          </dd>
        </div>
      </dl>
      <p className="text-xs text-on-surface-variant">노래 구간은 10분마다 확인해요. 감지하면 알림으로 알려 드려요.</p>
      <button type="button" className={BUTTON_OUTLINE} disabled={sending} onClick={() => void stop()}>
        <Square aria-hidden="true" className={ICON} />
        중지하고 분석
      </button>
      {error && <p role="alert" className="text-error">중지하지 못했어요. 잠시 후 다시 시도해 주세요</p>}
    </section>
  );
}
