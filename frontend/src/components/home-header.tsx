"use client";

import { type JSX, type ReactNode, useEffect, useState } from "react";
import { API_URL } from "@/lib/auth";
import { isRecord } from "@/lib/guards";

type JobStats = { videoCount: number; songCount: number; activeCount: number };
type Connection = "checking" | "connected" | "down";

const CONNECTION: Record<Connection, { label: string; dot: string; text: string }> = {
  checking: { label: "분석 서버 확인 중", dot: "bg-outline", text: "text-on-surface" },
  connected: { label: "분석 서버 연결됨", dot: "bg-tertiary", text: "text-on-surface" },
  down: { label: "분석 서버에 연결할 수 없어요", dot: "bg-error", text: "text-error" },
};

function isJobStats(value: unknown): value is JobStats {
  return isRecord(value) && typeof value.videoCount === "number"
    && typeof value.songCount === "number" && typeof value.activeCount === "number";
}

async function fetchConnection(): Promise<Connection> {
  try {
    const res = await fetch(`${API_URL}/health`);
    const body: unknown = res.status === 200 ? await res.json() : null;
    return isRecord(body) && body.status === "ok" ? "connected" : "down";
  } catch {
    return "down";
  }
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
  const [connection, setConnection] = useState<Connection>("checking");
  const [stats, setStats] = useState<JobStats | null>(null);

  useEffect(() => {
    fetchConnection().then(setConnection);
    fetchStats().then(setStats);
  }, []);

  const appearance = CONNECTION[connection];
  return (
    <header className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-center">
      <div className="flex flex-col gap-4">
        <p role="status" className="inline-flex w-fit flex-wrap items-center gap-2 rounded-full border border-outline-variant bg-surface-container-low px-3 py-1 text-sm">
          <span aria-hidden="true" className={`size-2 rounded-full ${appearance.dot}`} />
          <span className={appearance.text}>{appearance.label}</span>
          {connection === "connected" && stats && (
            <span className="text-on-surface-variant">
              {stats.activeCount === 0 ? "· 진행 중인 작업 없음" : `· 분석 중 ${stats.activeCount}개`}
            </span>
          )}
        </p>
        {children}
      </div>
    </header>
  );
}
