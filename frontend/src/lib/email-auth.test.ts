import { afterEach, expect, it, vi } from "vitest";
import { API_URL } from "./auth";
import { signup, login, resendVerification, forgotPassword, resetPassword, type AuthResult } from "./email-auth";

afterEach(() => vi.unstubAllGlobals());

const requests: {
  path: string;
  body: Record<string, string | boolean>;
  call: () => Promise<AuthResult | boolean>;
  outcomes: Record<number, AuthResult | boolean>;
  failed: AuthResult | boolean;
}[] = [
  { path: "/auth/signup", body: { email: "a@x.com", password: "abc12345" }, call: () => signup("a@x.com", "abc12345"), outcomes: { 201: { kind: "ok" }, 409: { kind: "conflict" }, 422: { kind: "invalid", field: "email" } }, failed: { kind: "failed" } },
  { path: "/auth/login", body: { email: "a@x.com", password: "abc12345", remember: true }, call: () => login("a@x.com", "abc12345", true), outcomes: { 200: { kind: "ok" }, 401: { kind: "unauthorized" }, 422: { kind: "invalid", field: "email" } }, failed: { kind: "failed" } },
  { path: "/auth/verify/resend", body: {}, call: resendVerification, outcomes: { 204: true }, failed: false },
  { path: "/auth/password/forgot", body: { email: "a@x.com" }, call: () => forgotPassword("a@x.com"), outcomes: { 204: { kind: "ok" }, 422: { kind: "invalid", field: "email" } }, failed: { kind: "failed" } },
  { path: "/auth/password/reset", body: { token: "token", password: "abc12345" }, call: () => resetPassword("token", "abc12345"), outcomes: { 204: { kind: "ok" }, 400: { kind: "badToken" }, 422: { kind: "invalid", field: "email" } }, failed: { kind: "failed" } },
];

it("posts all email auth requests as credentialed JSON and maps endpoint status codes", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  for (const request of requests) {
    for (const status of [200, 201, 204, 400, 401, 409, 422, 500]) {
      fetchMock.mockResolvedValueOnce(new Response(status === 422 ? JSON.stringify({ detail: [{ loc: ["body", "email"] }] }) : null, { status }));
      expect(await request.call()).toEqual(request.outcomes[status] ?? request.failed);
      expect(fetchMock).toHaveBeenLastCalledWith(`${API_URL}${request.path}`, {
        method: "POST", credentials: "include", headers: { "Content-Type": "application/json" }, body: JSON.stringify(request.body),
      });
    }
    fetchMock.mockRejectedValueOnce(new TypeError("network unavailable"));
    expect(await request.call()).toEqual(request.failed);
  }
  fetchMock.mockResolvedValueOnce(new Response(null, { status: 200 }));
  await login("a@x.com", "abc12345", false);
  expect(fetchMock).toHaveBeenLastCalledWith(`${API_URL}/auth/login`, expect.objectContaining({ body: JSON.stringify({ email: "a@x.com", password: "abc12345", remember: false }) }));
});

it("uses the first validation error's last location and safely handles malformed errors", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  for (const request of requests.filter((request) => request.path !== "/auth/verify/resend")) {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ detail: [{ loc: ["body", "nested", "password"] }, { loc: ["body", "email"] }] }), { status: 422 }));
    expect(await request.call()).toEqual({ kind: "invalid", field: "password" });
    for (const body of [null, {}, { detail: null }, { detail: [] }, { detail: [null] }, { detail: [{}] }, { detail: [{ loc: null }] }, { detail: [{ loc: [] }] }, { detail: [{ loc: [0] }] }]) {
      fetchMock.mockResolvedValueOnce(new Response(JSON.stringify(body), { status: 422 }));
      expect(await request.call()).toEqual({ kind: "invalid", field: "" });
    }
    fetchMock.mockResolvedValueOnce(new Response("invalid JSON", { status: 422 }));
    expect(await request.call()).toEqual({ kind: "failed" });
  }
});
