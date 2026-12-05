import { API_URL } from "./auth";
import { isRecord } from "./guards";

export type NotificationKind = "job_done" | "job_partial" | "job_failed" | "stream_song";
export type AppNotification = { id: number; kind: NotificationKind; jobId: number; jobTitle: string | null; createdAt: string; read: boolean };
export type NotificationList = { unreadCount: number; items: AppNotification[] };
export const NOTIFICATION_TEXT: Record<NotificationKind, string> = { job_done: "분석이 끝났어요", job_partial: "일부만 분석했어요", job_failed: "분석에 실패했어요", stream_song: "실시간 모니터가 노래 구간을 감지했어요" };

function isNotification(value: unknown): value is AppNotification {
  return isRecord(value)
    && typeof value.id === "number"
    && (value.kind === "job_done" || value.kind === "job_partial" || value.kind === "job_failed" || value.kind === "stream_song")
    && typeof value.jobId === "number"
    && (value.jobTitle === null || typeof value.jobTitle === "string")
    && typeof value.createdAt === "string"
    && typeof value.read === "boolean";
}

function isNotificationList(value: unknown): value is NotificationList {
  return isRecord(value) && typeof value.unreadCount === "number"
    && Array.isArray(value.items) && value.items.every(isNotification);
}

export async function fetchNotifications(): Promise<NotificationList | null> {
  try {
    const res = await fetch(`${API_URL}/notifications`, { credentials: "include" });
    const body: unknown = res.status === 200 ? await res.json() : null;
    return isNotificationList(body) ? body : null;
  } catch {
    return null;
  }
}

export async function markAllRead(): Promise<boolean> {
  try {
    const res = await fetch(`${API_URL}/notifications/read-all`, { method: "POST", credentials: "include" });
    return res.status === 204;
  } catch {
    return false;
  }
}
