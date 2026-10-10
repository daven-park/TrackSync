import { expect, test } from "@playwright/test";

const API_URL = "http://localhost:8000";

test("starts signed in as the e2e user", async ({ page }) => {
  const response = await page.request.get(`${API_URL}/auth/me`);

  expect(response.status()).toBe(200);
  expect(await response.json()).toMatchObject({ email: "e2e@example.com" });
});

test.describe("signed out", () => {
  test.use({ storageState: { cookies: [], origins: [] } });

  test("an empty storage state is signed out", async ({ page }) => {
    const response = await page.request.get(`${API_URL}/auth/me`);

    expect(response.status()).toBe(401);
  });
});
