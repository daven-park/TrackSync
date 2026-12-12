import { afterEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "./auth";

describe("fetchMe", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("returns the user when /auth/me answers 200 with an id and an email", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ id: 1, email: "user@example.com" }),
    });
    vi.stubGlobal("fetch", fetchMock);

    await expect(fetchMe()).resolves.toEqual({ id: 1, email: "user@example.com", emailVerified: true });
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/auth/me", {
      credentials: "include",
    });
  });

  it.each([true, false])("preserves emailVerified when it is %s", async (emailVerified) => {
    const body = { id: 1, email: "user@example.com", emailVerified };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => body }));

    await expect(fetchMe()).resolves.toEqual(body);
  });

  it.each(["no", null, 0, undefined])(
    "rejects a present non-boolean emailVerified (%s)",
    async (emailVerified) => {
      const body = { id: 1, email: "user@example.com", emailVerified };
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => body }));

      await expect(fetchMe()).resolves.toBeNull();
    },
  );

  it("returns null when /auth/me answers 401", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 401 }));

    await expect(fetchMe()).resolves.toBeNull();
  });

  it("returns null on a network error", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    await expect(fetchMe()).resolves.toBeNull();
  });

  it.each([
    ["an object without an email", { id: 1 }],
    ["an object with a string id", { id: "1", email: "user@example.com" }],
    ["an object with a numeric email", { id: 1, email: 5 }],
    ["null", null],
    ["a string", "user@example.com"],
  ])("returns null when the body is not a user (%s)", async (_label, body) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => body }));

    await expect(fetchMe()).resolves.toBeNull();
  });
});
