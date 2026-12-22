import { expect, it } from "vitest";

import { playerStatusFromYt, trackPressAction } from "./player";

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

it.each([
  ["playing", "pause"],
  ["buffering", "pause"],
  ["paused", "resume"],
  ["ended", "start"],
  ["cued", "start"],
  ["unstarted", "start"],
  ["loading", "start"],
] as const)("decides what pressing a track does", (status, sameTrackAction) => {
  expect(trackPressAction(1, 1, status)).toBe(sameTrackAction);
  expect(trackPressAction(1, 2, status)).toBe("start");
  expect(trackPressAction(1, null, status)).toBe("start");
});
