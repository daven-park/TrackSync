import { afterEach, describe, expect, it, vi } from "vitest";

import { videoIdFromUrl } from "./youtube";

describe("videoIdFromUrl", () => {
  it("extracts a YouTube video id from a URL", () => {
    expect(videoIdFromUrl("https://www.youtube.com/watch?v=abc123")).toBe("abc123");
    expect(videoIdFromUrl("https://youtu.be/abc123")).toBe("abc123");
    expect(videoIdFromUrl("https://m.youtube.com/watch?v=abc123")).toBe("abc123");
    expect(videoIdFromUrl("https://youtube.com/watch?v=abc123")).toBe("abc123");
    expect(videoIdFromUrl("https://youtu.be/abc123/extra?x=1")).toBe("abc123");
    expect(videoIdFromUrl("https://notyoutube.com/watch?v=abc123")).toBeNull();
    expect(videoIdFromUrl("https://youtube.com.example/watch?v=abc123")).toBeNull();
    expect(videoIdFromUrl("https://www.youtube.com/embed/abc123")).toBe("abc123");
    expect(videoIdFromUrl("https://www.youtube.com/shorts/abc123")).toBe("abc123");

    expect(videoIdFromUrl(null)).toBeNull();
    expect(videoIdFromUrl("not a url")).toBeNull();
    expect(videoIdFromUrl("https://example.com/watch?v=abc123")).toBeNull();
    expect(videoIdFromUrl("https://www.youtube.com/watch?v=")).toBeNull();
    expect(videoIdFromUrl("https://www.youtube.com/channel/abc123")).toBeNull();
    expect(videoIdFromUrl("https://youtu.be/")).toBeNull();
  });
});

describe("loadYouTubeIframeApi", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    document.head.querySelectorAll("script").forEach((script) => script.remove());
    vi.resetModules();
  });

  it("resolves right away when window.YT.Player already exists", async () => {
    vi.stubGlobal("YT", { Player: vi.fn(), PlayerState: { PLAYING: 1 } });
    const { loadYouTubeIframeApi: load } = await import("./youtube");

    await expect(load()).resolves.toBeUndefined();
    expect(document.head.querySelector("script")).toBeNull();
  });

  it("loads the script once and resolves when YouTube calls the ready callback", async () => {
    const existingReady = vi.fn();
    vi.stubGlobal("onYouTubeIframeAPIReady", existingReady);
    const { loadYouTubeIframeApi: load } = await import("./youtube");

    const first = load();
    const second = load(); // a second caller before the script has loaded must not add another <script>
    expect(document.head.querySelectorAll("script")).toHaveLength(1);
    expect(document.head.querySelector("script")?.src).toBe("https://www.youtube.com/iframe_api");

    window.onYouTubeIframeAPIReady?.();
    expect(existingReady).toHaveBeenCalledOnce();
    await expect(first).resolves.toBeUndefined();
    await expect(second).resolves.toBeUndefined();
  });
});
