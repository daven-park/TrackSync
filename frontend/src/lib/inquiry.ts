import { API_URL } from "./auth";
import { isRecord } from "./guards";

export type InquiryKind = "studio" | "enterprise" | "other";
export type InquiryInput = { name: string; email: string; kind: InquiryKind; message: string };
export type InquiryResult = { kind: "ok" } | { kind: "invalid"; field: string } | { kind: "failed" };

export async function submitInquiry(input: InquiryInput): Promise<InquiryResult> {
  try {
    const res = await fetch(`${API_URL}/inquiries`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    });
    if (res.status === 201) return { kind: "ok" };
    if (res.status !== 422) return { kind: "failed" };
    const body: unknown = await res.json();
    const first: unknown = isRecord(body) && Array.isArray(body.detail) ? body.detail[0] : null;
    const field: unknown = isRecord(first) && Array.isArray(first.loc) ? first.loc.at(-1) : null;
    return { kind: "invalid", field: typeof field === "string" ? field : "" };
  } catch {
    return { kind: "failed" };
  }
}
