"use client";

import { type JSX, type ReactNode, useEffect, useState } from "react";
import { Film, Music } from "lucide-react";
import { API_URL } from "@/lib/auth";
import { isRecord } from "@/lib/guards";
import { fetchServerStatus, type ServerStatus } from "@/lib/server-status";
import { CARD, ICON } from "./ui";

type JobStats = { videoCount: number; songCount: number; activeCount: number };

function isJobStats(value: unknown): value is JobStats {
  return isRecord(value) && typeof value.videoCount === "number"
    && typeof value.songCount === "number" && typeof value.activeCount === "number";
}

async function fetchStats(): Promise<JobStats | null> {
  try {
    const res = await fetch(`${API_URL}/jobs/stats`, { credentials: "include" });
    const body: unknown = res.status === 200 ? await res.json() : null;
    return isJobStats(body) ? body : null;
  } catch {
    return null;
  }
}

export function HomeHeader({ children }: { children: ReactNode }): JSX.Element {
  const [connection, setConnection] = useState<ServerStatus>("checking");
  const [stats, setStats] = useState<JobStats | null>(null);

  useEffect(() => {
    fetchServerStatus().then(setConnection);
    fetchStats().then(setStats);
  }, []);

  const down = connection === "down";
  return (
    <header className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-center">
      <div className="flex flex-col gap-4">
        {down ? (
          <p role="status" className="inline-flex items-center gap-2 text-sm text-error">
            <span aria-hidden="true" className="size-2 rounded-full bg-error" />
            분석 서버에 연결할 수 없어요
          </p>
        ) : connection === "connected" && stats && stats.activeCount > 0 && (
          <p role="status" className="text-sm font-medium text-secondary">분석 중 {stats.activeCount}개</p>
        )}
        {children}
      </div>
      {stats && (
        <section aria-label="내 기록" className={`${CARD} grid grid-cols-2 divide-x divide-outline-variant p-4 md:p-6 lg:min-w-80`}>
          <div className="flex flex-col gap-1 pr-4">
            <p className="flex items-center gap-2 text-sm text-on-surface-variant">
              <Music aria-hidden="true" className={ICON} />
              지금까지 정리한 곡
            </p>
            <p className="text-3xl md:text-4xl font-bold tabular-nums text-on-surface">
              {stats.songCount.toLocaleString("ko-KR")}<span className="ml-1 text-base font-semibold text-secondary">곡</span>
            </p>
          </div>
          <div className="flex flex-col gap-1 pl-4">
            <p className="flex items-center gap-2 text-sm text-on-surface-variant">
              <Film aria-hidden="true" className={ICON} />
              분석한 영상
            </p>
            <p className="text-3xl md:text-4xl font-bold tabular-nums text-on-surface">
              {stats.videoCount.toLocaleString("ko-KR")}<span className="ml-1 text-base font-semibold text-secondary">개</span>
            </p>
          </div>
        </section>
      )}
    </header>
  );
}
