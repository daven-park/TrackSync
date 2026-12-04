import { afterEach, expect, it, vi } from "vitest";
import { API_URL } from "./auth";
import { fetchMonthUsage } from "./usage";

afterEach(() => vi.unstubAllGlobals());

it("fetches this month's usage with credentials", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  for (const monthSeconds of [4200, 0, 1.5]) {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ monthSeconds })));
    expect(await fetchMonthUsage()).toBe(monthSeconds);
    expect(fetchMock).toHaveBeenLastCalledWith(`${API_URL}/jobs/usage`, { credentials: "include" });
  }
});

it("returns null for unavailable or malformed usage", async () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  for (const body of [null, {}, { monthSeconds: "4200" }, { monthSeconds: null }]) {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify(body)));
    expect(await fetchMonthUsage()).toBeNull();
  }
  for (const status of [401, 500, 201]) {
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({ monthSeconds: 4200 }), { status }));
    expect(await fetchMonthUsage()).toBeNull();
  }
  fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));
  expect(await fetchMonthUsage()).toBeNull();
  fetchMock.mockResolvedValueOnce(new Response("invalid JSON"));
  expect(await fetchMonthUsage()).toBeNull();
});
