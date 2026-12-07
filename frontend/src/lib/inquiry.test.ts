import { afterEach, expect, it, vi } from "vitest";
import { API_URL } from "./auth";
import { submitInquiry, type InquiryInput } from "./inquiry";

afterEach(() => vi.unstubAllGlobals());

const input: InquiryInput = { name: "김스트리머", email: "me@example.com", kind: "studio", message: "MCN 소속 채널 5개입니다." };

it("posts an inquiry as JSON without credentials and accepts 201", async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ id: 7 }), { status: 201 }));
  vi.stubGlobal("fetch", fetchMock);

  expect(await submitInquiry(input)).toEqual({ kind: "ok" });
  expect(fetchMock).toHaveBeenCalledWith(`${API_URL}/inquiries`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  expect(fetchMock.mock.calls[0][1]).not.toHaveProperty("credentials");
});

it("returns the first validation field or a safe failure result", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  for (const field of ["email", "name", "message", "kind"]) {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({
      detail: [{ loc: ["body", field] }, { loc: ["body", "other"] }],
    }), { status: 422 }));
    expect(await submitInquiry(input)).toEqual({ kind: "invalid", field });
  }
  for (const body of [
    null, {}, { detail: null }, { detail: {} }, { detail: [] }, { detail: [null] },
    { detail: [{}] }, { detail: [{ loc: null }] }, { detail: [{ loc: {} }] },
    { detail: [{ loc: [] }] }, { detail: [{ loc: ["body", 1] }] },
  ]) {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify(body), { status: 422 }));
    expect(await submitInquiry(input)).toEqual({ kind: "invalid", field: "" });
  }
  for (const status of [200, 401, 500]) {
    fetchMock.mockResolvedValueOnce(new Response(null, { status }));
    expect(await submitInquiry(input)).toEqual({ kind: "failed" });
  }
  fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));
  expect(await submitInquiry(input)).toEqual({ kind: "failed" });
  fetchMock.mockResolvedValueOnce(new Response("invalid JSON", { status: 422 }));
  expect(await submitInquiry(input)).toEqual({ kind: "failed" });
});
