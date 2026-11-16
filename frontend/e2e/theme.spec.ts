import { expect, test } from "@playwright/test";

// specs/030: the browser paints the studio palette in both color schemes (values from the contract table).
const PALETTE = {
  light: { background: "rgb(246, 241, 231)", onSurface: "rgb(33, 29, 23)", primary: "rgb(154, 75, 5)" },
  dark: { background: "rgb(22, 20, 15)", onSurface: "rgb(236, 229, 216)", primary: "rgb(240, 165, 58)" },
} as const;

test.describe("signed out", () => {
  test.use({ storageState: { cookies: [], origins: [] } });

  for (const scheme of ["light", "dark"] as const) {
    test(`paints the studio palette in ${scheme}`, async ({ page }) => {
      // The signed-out check (`GET /auth/me` -> 401) is logged by the browser as a failed resource; that is expected here.
      const errors: string[] = [];
      page.on(
        "console",
        (message) => message.type() === "error" && !message.text().includes("401") && errors.push(message.text()),
      );
      await page.emulateMedia({ colorScheme: scheme });
      await page.goto("/login");
      const google = page.getByRole("link", { name: "Google 계정으로 계속하기" });
      await expect(google).toBeVisible();

      await expect(page.locator("body")).toHaveCSS("background-color", PALETTE[scheme].background);
      await expect(google).toHaveCSS("color", PALETTE[scheme].onSurface);
      const primary = await page.evaluate(() =>
        getComputedStyle(document.documentElement).getPropertyValue("--color-primary").trim(),
      );
      expect(primary).toBe(scheme === "light" ? "#9a4b05" : "#f0a53a");
      expect(errors).toEqual([]);
    });
  }
});
