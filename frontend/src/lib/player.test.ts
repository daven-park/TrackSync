import { expect, it } from "vitest";

import { playerStatusFromYt } from "./player";

it("names every YouTube player state and ignores unknown codes", () => {
  expect(playerStatusFromYt(-1)).toBe("unstarted");
  expect(playerStatusFromYt(0)).toBe("ended");
  expect(playerStatusFromYt(1)).toBe("playing");
  expect(playerStatusFromYt(2)).toBe("paused");
  expect(playerStatusFromYt(3)).toBe("buffering");
  expect(playerStatusFromYt(5)).toBe("cued");
  expect(playerStatusFromYt(4)).toBeNull();
  expect(playerStatusFromYt(99)).toBeNull();
});
