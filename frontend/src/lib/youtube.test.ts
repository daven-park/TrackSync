import { describe, expect, it } from "vitest";

import { videoIdFromUrl } from "./youtube";

describe("videoIdFromUrl", () => {
  it("extracts a YouTube video id from a URL", () => {
    expect(videoIdFromUrl("https://www.youtube.com/watch?v=abc123")).toBe("abc123");
    expect(videoIdFromUrl("https://youtu.be/abc123")).toBe("abc123");
    expect(videoIdFromUrl("https://m.youtube.com/watch?v=abc123")).toBe("abc123");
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
