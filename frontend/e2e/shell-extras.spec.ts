import { expect, test } from "@playwright/test";

import { finishedJob } from "./finished-job";

test("receives a finished job notification, opens its result and marks it read with usage visible", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  const cleared = await page.request.post("http://localhost:8000/notifications/read-all");
  expect(cleared.status()).toBe(204);

  await finishedJob(page, "shell-extras");
  const resultUrl = page.url();
  const jobPath = new URL(resultUrl).pathname;
  const title = await page.getByRole("heading", { level: 1 }).innerText();
  await page.goto("/");

  const unreadBell = page.getByRole("button", { name: /^알림 \(안 읽음 [1-9]\d*개\)$/ });
  await expect(unreadBell).toBeVisible();
  await expect(unreadBell.locator('span[aria-hidden="true"]')).toBeVisible();
  await unreadBell.click();
  const notifications = page.getByRole("region", { name: "알림 목록" });
  const notification = notifications.getByRole("link").filter({ hasText: title });
  await expect(notification).toBeVisible();
  await expect(notification).toHaveAttribute("href", jobPath);
  await notification.click();
  await expect(page).toHaveURL(resultUrl);
  await expect(notifications).toBeHidden();

  await page.getByRole("button", { name: /^알림/ }).click();
  await notifications.getByRole("button", { name: "모두 읽음" }).click();
  await expect(notifications.getByRole("button", { name: "모두 읽음" })).toBeDisabled();
  const readBell = page.getByRole("button", { name: /^알림/ });
  await expect(readBell).toHaveAccessibleName("알림");
  await expect(readBell.locator('span[aria-hidden="true"]')).toHaveCount(0);
  await expect(page.getByRole("region", { name: "이번 달 사용량" })).toBeVisible();
});
