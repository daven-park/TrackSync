import { API_URL } from "./auth";
import { isRecord } from "./guards";

export type ShareState = { kind: "ok"; token: string | null } | { kind: "failed" };

async function requestShare(jobId: number, method: "GET" | "POST"): Promise<ShareState> {
  try {
    const response = await fetch(`${API_URL}/jobs/${jobId}/share`, { method, credentials: "include" });
    if (response.status !== 200) return { kind: "failed" };
    const body: unknown = await response.json();
    if (isRecord(body) && (body.token === null || typeof body.token === "string")) {
      return { kind: "ok", token: body.token };
    }
    return { kind: "failed" };
  } catch {
    return { kind: "failed" };
  }
}

export function fetchShare(jobId: number): Promise<ShareState> {
  return requestShare(jobId, "GET");
}

export function createShare(jobId: number): Promise<ShareState> {
  return requestShare(jobId, "POST");
}

export async function deleteShare(jobId: number): Promise<boolean> {
  try {
    const response = await fetch(`${API_URL}/jobs/${jobId}/share`, { method: "DELETE", credentials: "include" });
    return response.status === 204;
  } catch {
    return false;
  }
}

export function shareUrl(token: string): string {
  return `${window.location.origin}/shared/${token}`;
}
