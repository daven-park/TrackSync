import { afterEach, describe, expect, it, vi } from "vitest";

import { copyText } from "./clipboard";

describe("copyText", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("writes text to the clipboard", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });

    await expect(copyText("00:14:32 윤하 - 사건의 지평선")).resolves.toBe(true);
    expect(writeText).toHaveBeenCalledWith("00:14:32 윤하 - 사건의 지평선");
  });

  it("reports failure when writing is refused or unsupported", async () => {
    vi.stubGlobal("navigator", { clipboard: { writeText: vi.fn().mockRejectedValue(new DOMException("denied", "NotAllowedError")) } });
    await expect(copyText("x")).resolves.toBe(false);

    vi.stubGlobal("navigator", {}); // no Clipboard API (an insecure page, an old browser)
    await expect(copyText("x")).resolves.toBe(false);
  });
});
