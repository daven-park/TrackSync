import { API_URL } from "./auth";
import { isRecord } from "./guards";
import { isJobStatus, type JobStatus } from "./job-status";

export type MonitorStopReason = "ended" | "stopped" | "limit" | "interrupted";
export type Monitor = {
  jobId: number; url: string; title: string | null; channelName: string | null; thumbnailUrl: string | null;
  status: JobStatus; startedAt: string; endedAt: string | null; stopReason: MonitorStopReason | null;
  detectedSegments: number; lastDetectedSeconds: number | null; maxSeconds: number;
};
export type StartResult = { kind: "ok"; monitor: Monitor } | { kind: "invalid"; detail: string }
  | { kind: "busy" } | { kind: "unverified" } | { kind: "failed" };
export const STOP_REASON_LABEL: Record<MonitorStopReason, string> = {
  ended: "방송 종료", stopped: "직접 중지", limit: "8시간 도달", interrupted: "서버 재시작",
};

function isMonitor(value: unknown): value is Monitor {
  return isRecord(value)
    && typeof value.jobId === "number"
    && typeof value.url === "string"
    && (value.title === null || typeof value.title === "string")
    && (value.channelName === null || typeof value.channelName === "string")
    && (value.thumbnailUrl === null || typeof value.thumbnailUrl === "string")
    && isJobStatus(value.status)
    && typeof value.startedAt === "string"
    && (value.endedAt === null || typeof value.endedAt === "string")
    && (value.stopReason === null || value.stopReason === "ended" || value.stopReason === "stopped"
      || value.stopReason === "limit" || value.stopReason === "interrupted")
    && typeof value.detectedSegments === "number"
    && (value.lastDetectedSeconds === null || typeof value.lastDetectedSeconds === "number")
    && typeof value.maxSeconds === "number";
}

export async function fetchMonitors(): Promise<{ kind: "ok"; items: Monitor[] } | { kind: "signedOut" } | { kind: "failed" }> {
  try {
    const response = await fetch(`${API_URL}/monitors`, { credentials: "include" });
    if (response.status === 401) return { kind: "signedOut" };
    if (response.status !== 200) return { kind: "failed" };
    const body: unknown = await response.json();
    if (isRecord(body) && Array.isArray(body.items) && body.items.every(isMonitor)) {
      return { kind: "ok", items: body.items };
    }
    return { kind: "failed" };
  } catch {
    return { kind: "failed" };
  }
}

export async function startMonitor(url: string): Promise<StartResult> {
  try {
    const response = await fetch(`${API_URL}/monitors`, {
      method: "POST", credentials: "include", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url, consent: true }),
    });
    if (response.status === 409) return { kind: "busy" };
    if (response.status === 403) return { kind: "unverified" };
    if (response.status === 422) {
      const body: unknown = await response.json();
      return isRecord(body) && typeof body.detail === "string"
        ? { kind: "invalid", detail: body.detail } : { kind: "failed" };
    }
    if (response.status !== 201) return { kind: "failed" };
    const body: unknown = await response.json();
    return isMonitor(body) ? { kind: "ok", monitor: body } : { kind: "failed" };
  } catch {
    return { kind: "failed" };
  }
}

export async function stopMonitor(jobId: number): Promise<boolean> {
  try {
    const response = await fetch(`${API_URL}/monitors/${jobId}/stop`, { method: "POST", credentials: "include" });
    return response.status === 202;
  } catch {
    return false;
  }
}
