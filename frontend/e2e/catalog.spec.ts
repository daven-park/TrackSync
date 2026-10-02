import { expect, test } from "@playwright/test";

test("catalog page renders songs fetched from the real backend", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByRole("heading", { name: "Song Catalog" })).toBeVisible();

  const rowCount = await page.getByRole("row").count();
  expect(rowCount).toBeGreaterThan(1); // header row + at least one song row
});
