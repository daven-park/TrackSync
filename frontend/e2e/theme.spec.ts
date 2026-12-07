import { expect, test } from "@playwright/test";

// specs/075: the browser paints the service theme in both color schemes (values from the contract table).
const PALETTE = {
  light: { background: "rgb(255, 255, 255)", onSurface: "rgb(10, 10, 10)" },
  dark: { background: "rgb(0, 0, 0)", onSurface: "rgb(250, 250, 250)" },
} as const;

test.describe("signed out", () => {
  test.use({ storageState: { cookies: [], origins: [] } });

  for (const scheme of ["light", "dark"] as const) {
    test(`paints the service palette and Pretendard in ${scheme}`, async ({ page }) => {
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
      const found = await page.evaluate(async () => {
        await document.fonts.ready;
        const style = getComputedStyle(document.documentElement);
        return {
          accent: style.getPropertyValue("--color-primary-container").trim(),
          pretendard: style.getPropertyValue("--font-pretendard").trim(), // next/font's family name for Pretendard
          bodyFont: getComputedStyle(document.body).fontFamily,
        };
      });
      expect(found.accent).toBe("#b3b9f4");
      expect(found.pretendard).not.toBe("");
      expect(found.bodyFont).toContain(found.pretendard.split(",")[0].replaceAll(/["']/g, ""));
      expect(errors).toEqual([]);
    });
  }
});
