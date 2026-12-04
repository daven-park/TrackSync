import { randomUUID } from "node:crypto";
import { readdir, readFile, unlink } from "node:fs/promises";
import path from "node:path";
import { expect, test } from "@playwright/test";

const OUTBOX = path.resolve(__dirname, "../../data/e2e-mail");

async function newestMailLink(email: string, pathname: string): Promise<string> {
  const files = (await readdir(OUTBOX)).filter((file) => file.endsWith(`-${email}.txt`)).sort();
  const newest = files.at(-1);
  if (!newest) throw new Error("No email for the test user");
  const mail = await readFile(path.join(OUTBOX, newest), "utf-8");
  const link = mail.match(/https?:\/\/\S+/)?.[0];
  if (!link || new URL(link).pathname !== pathname) throw new Error("Missing expected mail link");
  return link;
}

test("signs up, verifies, signs in and resets a password using the mail outbox", async ({ browser }) => {
  const context = await browser.newContext({
    baseURL: "http://localhost:3000",
    storageState: { cookies: [], origins: [] },
  });
  const email = `email-auth-${randomUUID()}@example.com`;
  try {
    const page = await context.newPage();
    const password = "original12345";
    const newPassword = "changed12345";
    await page.goto("/login");
    await page.getByRole("tab", { name: "회원가입" }).click();
    const signup = page.getByRole("form", { name: "이메일로 회원가입" });
    await signup.getByLabel("이메일", { exact: true }).fill(email);
    await signup.getByLabel("비밀번호", { exact: true }).fill(password);
    await signup.getByRole("checkbox").check();
    await signup.getByRole("button", { name: "회원가입", exact: true }).click();
    await expect(signup.getByRole("status")).toHaveText("인증 메일을 보냈어요. 메일의 링크를 누르면 분석을 시작할 수 있어요");

    await page.goto(await newestMailLink(email, "/auth/verify"));
    await expect(page).toHaveURL("/login?verified=1");
    await expect(page.getByRole("status")).toHaveText("이메일 인증을 마쳤어요. 로그인해 주세요");
    const login = page.getByRole("form", { name: "이메일로 로그인" });
    await login.getByLabel("이메일", { exact: true }).fill(email);
    await login.getByLabel("비밀번호", { exact: true }).fill(password);
    await login.getByRole("checkbox", { name: "로그인 상태 유지" }).check();
    await login.getByRole("button", { name: "로그인", exact: true }).click();
    await expect(page).toHaveURL("/");
    await expect(page.getByRole("banner").getByText(email, { exact: true })).toBeVisible();
    await expect(page.getByRole("region", { name: "이메일 인증" })).toHaveCount(0);
    const session = (await context.cookies()).find((cookie) => cookie.name === "setlister_session");
    expect(session?.httpOnly).toBe(true);
    expect(session?.expires).toBeGreaterThan(Date.now() / 1000 + 29 * 24 * 60 * 60);

    await page.getByRole("button", { name: "로그아웃" }).click();
    await expect(page).toHaveURL("/login");
    await page.getByRole("link", { name: "비밀번호를 잊으셨나요?" }).click();
    await expect(page).toHaveURL("/password/forgot");
    await page.getByLabel("이메일", { exact: true }).fill(email);
    await page.getByRole("button", { name: "재설정 메일 보내기" }).click();
    await expect(page.getByRole("status")).toHaveText("가입된 이메일이라면 재설정 메일을 보냈어요");

    await page.goto(await newestMailLink(email, "/password/reset"));
    await page.getByLabel("새 비밀번호", { exact: true }).fill(newPassword);
    await page.getByLabel("비밀번호 확인", { exact: true }).fill(newPassword);
    await page.getByRole("button", { name: "비밀번호 바꾸기" }).click();
    await expect(page.getByRole("status")).toHaveText("비밀번호를 바꿨어요");
    await page.getByRole("link", { name: "로그인하기", exact: true }).click();
    await login.getByLabel("이메일", { exact: true }).fill(email);
    await login.getByLabel("비밀번호", { exact: true }).fill(newPassword);
    await login.getByRole("button", { name: "로그인", exact: true }).click();
    await expect(page).toHaveURL("/");
    await expect(page.getByRole("banner").getByText(email, { exact: true })).toBeVisible();
  } finally {
    await context.close();
    const files = await readdir(OUTBOX).catch(() => []);
    await Promise.all(files.filter((file) => file.endsWith(`-${email}.txt`))
      .map((file) => unlink(path.join(OUTBOX, file))));
  }
});
