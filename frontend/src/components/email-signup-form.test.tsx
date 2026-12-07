import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { signup, type AuthResult } from "@/lib/email-auth";
import { EmailSignupForm } from "./email-signup-form";
import { BUTTON_PRIMARY, INPUT, LINK } from "./ui";

vi.mock("@/lib/email-auth", () => ({ signup: vi.fn() }));
afterEach(() => vi.clearAllMocks());

function fillForm() {
  fireEvent.change(screen.getByLabelText("이메일"), { target: { value: "me@example.com" } });
  fireEvent.change(screen.getByLabelText("비밀번호"), { target: { value: "abc12345" } });
}

it("requires consent, submits signup and clears fields after sending verification", async () => {
  let finish: (result: AuthResult) => void = () => {};
  vi.mocked(signup).mockReturnValueOnce(new Promise((resolve) => { finish = resolve; }));
  render(<EmailSignupForm />);
  const form = screen.getByRole("form", { name: "이메일로 회원가입" });
  expect(form).toHaveClass("grid", "gap-4");
  const email = screen.getByLabelText("이메일");
  const password = screen.getByLabelText("비밀번호");
  expect(email).toBeRequired();
  expect(email).toHaveAttribute("type", "email");
  expect(email).toHaveAttribute("autocomplete", "email");
  expect(email).toHaveClass(...INPUT.split(" "));
  expect(password).toBeRequired();
  expect(password).toHaveAttribute("type", "password");
  expect(password).toHaveAttribute("autocomplete", "new-password");
  expect(screen.getByText("8자 이상, 영문과 숫자를 함께 써 주세요")).toHaveClass("text-xs", "text-on-surface-variant");
  expect(screen.getByRole("link", { name: "이용약관" })).toHaveAttribute("href", "/terms");
  expect(screen.getByRole("link", { name: "개인정보처리방침" })).toHaveAttribute("href", "/privacy");
  expect(screen.getByRole("link", { name: "이용약관" })).toHaveClass(...LINK.split(" "));
  expect(screen.getByRole("link", { name: "개인정보처리방침" })).toHaveClass(...LINK.split(" "));
  const consent = screen.getByRole("checkbox", { name: "이용약관과 개인정보처리방침에 동의해요" });
  expect(consent).toBeRequired();
  const button = screen.getByRole("button", { name: "회원가입" });
  expect(button).toHaveClass(...BUTTON_PRIMARY.split(" "), "w-full");
  expect(button).toBeDisabled();
  fillForm();
  await act(async () => fireEvent.submit(form));
  expect(signup).not.toHaveBeenCalled();
  fireEvent.click(consent);
  expect(button).toBeEnabled();
  fireEvent.click(consent);
  expect(button).toBeDisabled();
  fireEvent.click(consent);
  fireEvent.submit(form);
  expect(signup).toHaveBeenCalledExactlyOnceWith("me@example.com", "abc12345");
  expect(button).toBeDisabled();
  await act(async () => finish({ kind: "ok" }));
  expect(screen.getByRole("status")).toHaveTextContent("인증 메일을 보냈어요. 메일의 링크를 누르면 분석을 시작할 수 있어요");
  expect(screen.getByRole("status")).toHaveClass("text-sm", "text-tertiary");
  expect(email).toHaveValue("");
  expect(password).toHaveValue("");
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});

it("shows conflict, field and failure errors and allows a successful retry", async () => {
  render(<EmailSignupForm />);
  fillForm();
  fireEvent.click(screen.getByRole("checkbox"));
  const form = screen.getByRole("form", { name: "이메일로 회원가입" });
  const cases: [AuthResult, string][] = [
    [{ kind: "conflict" }, "이미 가입된 이메일이에요. 로그인해 주세요"],
    [{ kind: "invalid", field: "password" }, "비밀번호는 8자 이상, 영문과 숫자를 함께 써 주세요"],
    [{ kind: "invalid", field: "email" }, "이메일 형식을 확인해 주세요"],
    [{ kind: "failed" }, "가입하지 못했어요. 잠시 후 다시 시도해 주세요"],
  ];
  for (const [result, message] of cases) {
    vi.mocked(signup).mockResolvedValueOnce(result);
    await act(async () => fireEvent.submit(form));
    expect(screen.getByRole("alert")).toHaveTextContent(message);
    expect(screen.getByLabelText("이메일")).toHaveValue("me@example.com");
    expect(screen.getByLabelText("비밀번호")).toHaveValue("abc12345");
    expect(screen.getByRole("button", { name: "회원가입" })).toBeEnabled();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  }
  vi.mocked(signup).mockResolvedValueOnce({ kind: "ok" });
  await act(async () => fireEvent.submit(form));
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(screen.getByRole("status")).toBeVisible();
});
