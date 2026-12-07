import { expect, it } from "vitest";
import { isFinished, isJobStatus, JOB_STATUSES, JOB_STATUS } from "./job-status";

it("recognizes recording as an unfinished job with its label and color", () => {
  const status: unknown = "recording";
  expect(isJobStatus(status)).toBe(true);
  expect(JOB_STATUSES[0]).toBe("recording");
  if (isJobStatus(status)) {
    expect(JOB_STATUS[status]).toEqual({ label: "녹화 중", className: "text-error" });
    expect(isFinished(status)).toBe(false);
  }
});
