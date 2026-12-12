import { expect, test } from "@playwright/test";

test("opens pricing, shows yearly prices and sends an inquiry", async ({ page }) => {
  await page.goto("/");
  const pricingLink = page.getByRole("navigation", { name: "주 메뉴" }).getByRole("link", { name: "요금제 & 멤버십" });
  await pricingLink.click();
  await expect(page).toHaveURL(/\/pricing$/);
  await expect(pricingLink).toHaveAttribute("aria-current", "page");

  const pro = page.getByRole("article", { name: "Creator Pro" });
  await expect(pro.getByText("₩19,000", { exact: true })).toBeVisible();
  const cycle = page.getByRole("radiogroup", { name: "결제 주기" });
  await cycle.getByText("연간 (20% 할인)", { exact: true }).click();
  await expect(cycle.getByRole("radio", { name: "연간 (20% 할인)" })).toBeChecked();
  await expect(pro.getByText("₩15,200", { exact: true })).toBeVisible();
  await expect(pro.getByText("연 ₩182,400", { exact: true })).toBeVisible();

  const form = page.getByRole("form", { name: "문의 보내기" });
  await form.getByLabel("이름", { exact: true }).fill("요금제 e2e 문의");
  await form.getByLabel("이메일", { exact: true }).fill(`pricing-e2e-${Date.now()}@example.com`);
  await form.getByLabel("문의 종류", { exact: true }).selectOption("studio");
  await form.getByLabel("문의 내용", { exact: true }).fill("MCN 소속 채널 5개입니다.");
  const response = page.waitForResponse((res) => new URL(res.url()).pathname === "/inquiries" && res.request().method() === "POST");
  await form.getByRole("button", { name: "문의 보내기" }).click();
  expect((await response).status()).toBe(201);
  await expect(form.getByRole("status")).toHaveText("문의를 보냈어요. 남겨 주신 이메일로 답할게요");
  await expect(form.getByLabel("이름", { exact: true })).toHaveValue("");
  await expect(form.getByLabel("이메일", { exact: true })).toHaveValue("");
  await expect(form.getByLabel("문의 내용", { exact: true })).toHaveValue("");
});
