import { expect, test, type Page } from "@playwright/test";

function consoleErrors(page: Page) {
  const errors: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error" && !message.text().includes("401")) errors.push(message.text());
  });
  page.on("pageerror", (error) => errors.push(error.message));
  return errors;
}

const BLACK = "rgb(0, 0, 0)";
const WHITE = "rgb(255, 255, 255)";

test("keeps the chosen dark theme over a light OS across reload and pages", async ({ page }) => {
  const errors = consoleErrors(page);
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto("/");
  await page.setViewportSize({ width: 375, height: 812 });
  await expect(page.getByRole("button", { name: "로그아웃" })).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  const logo = page.getByText("TrackSync", { exact: true }).first();
  const header = page.getByRole("banner");
  expect(await logo.evaluate(el => el.getBoundingClientRect().right)).toBeLessThanOrEqual(
    await header.evaluate(el => el.getBoundingClientRect().left),
  );
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(375);
  await page.getByRole("button", { name: "다크 모드로 전환" }).click();
  const body = page.locator("body");
  await expect(body).toHaveCSS("background-color", BLACK);
  await page.reload({ waitUntil: "domcontentloaded" });
  expect(await page.locator("html").getAttribute("data-theme")).toBe("dark");
  await expect(body).toHaveCSS("background-color", BLACK);
  await page.goto("/login");
  await expect(body).toHaveCSS("background-color", BLACK);
  await page.goto("/settings");
  await page.getByRole("radio", { name: "라이트" }).click();
  await expect(body).toHaveCSS("background-color", WHITE);
  expect(errors).toEqual([]);
});

test("keeps a stored light theme over a dark OS", async ({ page }) => {
  const errors = consoleErrors(page);
  await page.emulateMedia({ colorScheme: "dark" });
  await page.addInitScript(() => localStorage.setItem("tracksync-theme", "light"));
  await page.goto("/");
  await expect(page.locator("body")).toHaveCSS("background-color", WHITE);
  expect(errors).toEqual([]);
});
