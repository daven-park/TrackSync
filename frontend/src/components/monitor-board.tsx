"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { formatDateTime } from "@/lib/format";
import { JOB_STATUS } from "@/lib/job-status";
import { fetchMonitors, STOP_REASON_LABEL } from "@/lib/monitors";
import { LiveMonitorCard } from "./live-monitor-card";
import { MonitorStartForm } from "./monitor-start-form";
import { BUTTON_OUTLINE_SM, CARD, LINK } from "./ui";

export function MonitorBoard() {
  const [result, setResult] = useState<Awaited<ReturnType<typeof fetchMonitors>>>();
  const reload = useCallback(() => { void fetchMonitors().then(setResult); }, []);
  const recording = result?.kind === "ok" ? result.items.find((monitor) => monitor.status === "recording") : undefined;
  const polling = recording !== undefined;

  useEffect(() => { void fetchMonitors().then(setResult); }, []);
  useEffect(() => {
    if (!polling) return;
    const timer = setInterval(reload, 5000);
    return () => clearInterval(timer);
  }, [polling, reload]);

  if (!result) return <p className="text-sm text-on-surface-variant">모니터를 불러오는 중</p>;
  if (result.kind === "signedOut") {
    return <p>로그인하면 라이브를 모니터할 수 있어요 <Link href="/login" className={LINK}>로그인</Link></p>;
  }
  if (result.kind === "failed") return <p role="alert" className="text-error">모니터를 불러오지 못했어요</p>;
  const past = result.items.filter((monitor) => monitor.status !== "recording");

  return (
    <>
      {recording ? <LiveMonitorCard monitor={recording} onStopped={reload} /> : <MonitorStartForm onStarted={reload} />}
      <section aria-label="지난 모니터" className="flex flex-col gap-3">
        <h2 className="text-lg font-semibold">지난 모니터</h2>
        {past.length === 0 ? <p className="text-sm text-on-surface-variant">아직 모니터한 방송이 없어요</p> : (
          <ul className={`${CARD} divide-y divide-outline-variant`}>
            {past.map((monitor) => (
              <li key={monitor.jobId} className="flex items-center gap-3 p-4">
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium">{monitor.title ?? "제목 없음"}</p>
                  <p className="text-xs text-on-surface-variant">
                    {formatDateTime(monitor.startedAt)} · {monitor.stopReason ? STOP_REASON_LABEL[monitor.stopReason] : JOB_STATUS[monitor.status].label}
                  </p>
                </div>
                {monitor.status === "failed" ? <span className="shrink-0 text-sm text-error">녹화된 내용 없음</span> : (
                  <Link href={`/jobs/${monitor.jobId}`} className={`${BUTTON_OUTLINE_SM} shrink-0`}>결과 보기</Link>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
