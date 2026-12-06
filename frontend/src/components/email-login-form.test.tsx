import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { login, type AuthResult } from "@/lib/email-auth";
import { EmailLoginForm } from "./email-login-form";
import { BUTTON_PRIMARY, FOCUS, INPUT, LINK } from "./ui";

const replace = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));
vi.mock("@/lib/email-auth", () => ({ login: vi.fn() }));
afterEach(() => vi.clearAllMocks());

function fillForm() {
  fireEvent.change(screen.getByLabelText("이메일"), { target: { value: "me@example.com" } });
  fireEvent.change(screen.getByLabelText("비밀번호"), { target: { value: "abc12345" } });
}

it("submits credentials and remember state, toggles the password and redirects after success", async () => {
  let finish: (result: AuthResult) => void = () => {};
  vi.mocked(login).mockReturnValueOnce(new Promise((resolve) => { finish = resolve; }));
  render(<EmailLoginForm />);
  const form = screen.getByRole("form", { name: "이메일로 로그인" });
  expect(form).toHaveClass("grid", "gap-4");
  const email = screen.getByLabelText("이메일");
  expect(email).toHaveAttribute("type", "email");
  expect(email).toHaveAttribute("autocomplete", "email");
  expect(email).toBeRequired();
  expect(email).toHaveClass(...INPUT.split(" "));
  const password = screen.getByLabelText("비밀번호");
  expect(password).toBeRequired();
  expect(password).toHaveAttribute("type", "password");
  expect(password).toHaveAttribute("autocomplete", "current-password");
  expect(password).toHaveClass(...INPUT.split(" "), "pr-10");
  const show = screen.getByRole("button", { name: "비밀번호 보기" });
  expect(show).toHaveAttribute("type", "button");
  expect(show).toHaveClass(...FOCUS.split(" "));
  fireEvent.click(show);
  expect(password).toHaveAttribute("type", "text");
  fireEvent.click(screen.getByRole("button", { name: "비밀번호 숨기기" }));
  expect(password).toHaveAttribute("type", "password");
  const forgot = screen.getByRole("link", { name: "비밀번호를 잊으셨나요?" });
  expect(forgot).toHaveAttribute("href", "/password/forgot");
  expect(forgot).toHaveClass(...LINK.split(" "));
  const remember = screen.getByRole("checkbox", { name: "로그인 상태 유지" });
  expect(remember).not.toBeChecked();
  expect(remember).toHaveClass("accent-secondary", ...FOCUS.split(" "));
  fillForm();
  const button = screen.getByRole("button", { name: "로그인" });
  expect(button).toHaveClass(...BUTTON_PRIMARY.split(" "), "w-full");
  fireEvent.submit(form);
  expect(login).toHaveBeenLastCalledWith("me@example.com", "abc12345", false);
  expect(button).toBeDisabled();
  expect(replace).not.toHaveBeenCalled();
  await act(async () => finish({ kind: "ok" }));
  expect(replace).toHaveBeenCalledWith("/");
  expect(button).toBeEnabled();
  fireEvent.click(remember);
  vi.mocked(login).mockResolvedValueOnce({ kind: "ok" });
  await act(async () => fireEvent.submit(form));
  expect(login).toHaveBeenLastCalledWith("me@example.com", "abc12345", true);
});

it("shows login errors and retains entered credentials for retry", async () => {
  render(<EmailLoginForm />);
  fillForm();
  const form = screen.getByRole("form", { name: "이메일로 로그인" });
  const cases: [AuthResult, string][] = [
    [{ kind: "unauthorized" }, "이메일 또는 비밀번호가 맞지 않아요"],
    [{ kind: "invalid", field: "email" }, "입력값을 확인해 주세요"],
    [{ kind: "failed" }, "로그인하지 못했어요. 잠시 후 다시 시도해 주세요"],
  ];
  for (const [result, message] of cases) {
    vi.mocked(login).mockResolvedValueOnce(result);
    await act(async () => fireEvent.submit(form));
    expect(screen.getByRole("alert")).toHaveTextContent(message);
    expect(screen.getByRole("alert")).toHaveClass("text-sm", "text-error");
    expect(screen.getByLabelText("이메일")).toHaveValue("me@example.com");
    expect(screen.getByLabelText("비밀번호")).toHaveValue("abc12345");
    expect(screen.getByRole("button", { name: "로그인" })).toBeEnabled();
    expect(replace).not.toHaveBeenCalled();
  }
  vi.mocked(login).mockResolvedValueOnce({ kind: "ok" });
  await act(async () => fireEvent.submit(form));
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(replace).toHaveBeenCalledWith("/");
});
