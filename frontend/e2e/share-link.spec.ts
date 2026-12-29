import { expect, test } from "@playwright/test";

import { addTrack, finishedJob } from "./finished-job";

test("shares a result link without login and revokes it", async ({ page, browser }) => {
  await finishedJob(page, "share-link");
  const title = `공유할 곡 ${Date.now()}`;
  await addTrack(page, "00:01", title);
  await expect(page.getByRole("region", { name: "트랙 목록" }).getByText(title)).toBeVisible();

  await page.getByRole("button", { name: "공유하기" }).click();
  const share = page.getByRole("region", { name: "공유 링크" });
  await share.getByRole("button", { name: "공유 링크 만들기" }).click();
  const address = share.getByRole("textbox", { name: "공유 링크 주소" });
  await expect(address).toBeVisible();
  const url = await address.inputValue();
  const guest = await browser.newContext({ storageState: { cookies: [], origins: [] } });
  try {
    const guestPage = await guest.newPage();
    await guestPage.goto(url);
    await expect(guestPage.getByRole("region", { name: "트랙 목록" }).getByText(title)).toBeVisible();
    await expect(guestPage.getByRole("navigation", { name: "주 메뉴" })).toHaveCount(0);
    await expect(guestPage.getByRole("button", { name: "로그아웃" })).toHaveCount(0);
    await expect(guestPage.getByRole("button", { name: "공유 링크 만들기" })).toHaveCount(0);

    await share.getByRole("button", { name: "공유 취소" }).click();
    await expect(share.getByRole("button", { name: "공유 링크 만들기" })).toBeVisible();
    await guestPage.reload();
    await expect(guestPage.getByText("공유가 끝났거나 없는 링크예요")).toBeVisible();
  } finally {
    await guest.close();
  }
});

test.describe("mobile share", () => {
  test.use({ hasTouch: true, viewport: { width: 375, height: 812 } });

  test("hands the public URL to the device and keeps copy available", async ({ page }) => {
    await page.addInitScript(() => {
      Object.defineProperty(navigator, "share", {
        value: async (data: ShareData) => { document.body.dataset.shared = data.url; },
      });
    });
    await finishedJob(page, "mobile-share");
    await page.getByRole("button", { name: "공유하기" }).click();
    await page.getByRole("button", { name: "공유 링크 만들기" }).click();
    const address = page.getByRole("textbox", { name: "공유 링크 주소" });
    await expect(address).toBeVisible();
    await expect(page.locator("body")).toHaveAttribute("data-shared", await address.inputValue());
    await expect(page.getByRole("button", { name: "링크 복사" })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(375);
    await page.getByRole("button", { name: "공유 취소" }).click();
    await expect(page.getByRole("button", { name: "공유 링크 만들기" })).toBeVisible();
  });
});
