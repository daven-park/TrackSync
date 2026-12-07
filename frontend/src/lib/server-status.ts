import { API_URL } from "./auth";
import { isRecord } from "./guards";

export type ServerStatus = "checking" | "connected" | "down";

export async function fetchServerStatus(): Promise<Exclude<ServerStatus, "checking">> {
  try {
    const res = await fetch(`${API_URL}/health`);
    const body: unknown = res.status === 200 ? await res.json() : null;
    return isRecord(body) && body.status === "ok" ? "connected" : "down";
  } catch {
    return "down";
  }
}
