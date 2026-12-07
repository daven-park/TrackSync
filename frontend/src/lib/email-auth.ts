import { API_URL } from "./auth";
import { isRecord } from "./guards";

export type AuthResult =
  | { kind: "ok" }
  | { kind: "invalid"; field: string }
  | { kind: "conflict" }
  | { kind: "unauthorized" }
  | { kind: "badToken" }
  | { kind: "failed" };

type StatusResult = Exclude<AuthResult, { kind: "invalid" }>;

async function post(
  path: string,
  input: Record<string, string | boolean>,
  outcomes: Readonly<Record<number, StatusResult>>,
): Promise<AuthResult> {
  try {
    const res = await fetch(`${API_URL}${path}`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    });
    if (res.status !== 422) return outcomes[res.status] ?? { kind: "failed" };
    const body: unknown = await res.json();
    const first: unknown = isRecord(body) && Array.isArray(body.detail) ? body.detail[0] : null;
    const field: unknown = isRecord(first) && Array.isArray(first.loc) ? first.loc.at(-1) : null;
    return { kind: "invalid", field: typeof field === "string" ? field : "" };
  } catch {
    return { kind: "failed" };
  }
}

export function signup(email: string, password: string): Promise<AuthResult> {
  return post("/auth/signup", { email, password }, { 201: { kind: "ok" }, 409: { kind: "conflict" } });
}

export function login(email: string, password: string, remember: boolean): Promise<AuthResult> {
  return post("/auth/login", { email, password, remember }, { 200: { kind: "ok" }, 401: { kind: "unauthorized" } });
}

export async function resendVerification(): Promise<boolean> {
  const result = await post("/auth/verify/resend", {}, { 204: { kind: "ok" } });
  return result.kind === "ok";
}

export function forgotPassword(email: string): Promise<AuthResult> {
  return post("/auth/password/forgot", { email }, { 204: { kind: "ok" } });
}

export function resetPassword(token: string, password: string): Promise<AuthResult> {
  return post("/auth/password/reset", { token, password }, { 204: { kind: "ok" }, 400: { kind: "badToken" } });
}
