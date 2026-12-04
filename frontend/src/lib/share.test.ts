import { afterEach, expect, it, vi } from "vitest";

import { createShare, deleteShare, fetchShare, shareUrl } from "./share";

afterEach(() => vi.unstubAllGlobals());

it("reads, creates and deletes a share", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  for (const { request, method } of [
    { request: fetchShare, method: "GET" },
    { request: createShare, method: "POST" },
  ]) {
    for (const token of ["t", null]) {
      fetchMock.mockResolvedValueOnce({ status: 200, json: async () => ({ token }) });
      expect(await request(7)).toEqual({ kind: "ok", token });
      expect(fetchMock).toHaveBeenLastCalledWith("http://localhost:8000/jobs/7/share", { method, credentials: "include" });
    }
    fetchMock.mockResolvedValueOnce({ status: 500 });
    expect(await request(7)).toEqual({ kind: "failed" });
    for (const body of [null, {}, { token: 1 }]) {
      fetchMock.mockResolvedValueOnce({ status: 200, json: async () => body });
      expect(await request(7)).toEqual({ kind: "failed" });
    }
    fetchMock.mockResolvedValueOnce({ status: 200, json: async () => { throw new SyntaxError("bad json"); } });
    expect(await request(7)).toEqual({ kind: "failed" });
    fetchMock.mockRejectedValueOnce(new TypeError("network failed"));
    expect(await request(7)).toEqual({ kind: "failed" });
  }

  fetchMock.mockResolvedValueOnce({ status: 204 });
  expect(await deleteShare(7)).toBe(true);
  expect(fetchMock).toHaveBeenLastCalledWith("http://localhost:8000/jobs/7/share", { method: "DELETE", credentials: "include" });
  for (const status of [200, 500]) {
    fetchMock.mockResolvedValueOnce({ status });
    expect(await deleteShare(7)).toBe(false);
  }
  fetchMock.mockRejectedValueOnce(new TypeError("network failed"));
  expect(await deleteShare(7)).toBe(false);
});

it("builds the share url from the origin", () => {
  expect(shareUrl("abc")).toBe(`${window.location.origin}/shared/abc`);
});
