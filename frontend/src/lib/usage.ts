import { API_URL } from "./auth";
import { isRecord } from "./guards";

export async function fetchMonthUsage(): Promise<number | null> {
  try {
    const res = await fetch(`${API_URL}/jobs/usage`, { credentials: "include" });
    const body: unknown = res.status === 200 ? await res.json() : null;
    return isRecord(body) && typeof body.monthSeconds === "number" ? body.monthSeconds : null;
  } catch {
    return null;
  }
}
