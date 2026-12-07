import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { forgotPassword, type AuthResult } from "@/lib/email-auth";
import ForgotPage from "@/app/password/forgot/page";
import { CARD, INPUT } from "./ui";

vi.mock("@/lib/email-auth", () => ({ forgotPassword: vi.fn() }));
afterEach(() => vi.clearAllMocks());

it("requests a reset link and uses the same notice for success and non-validation failures", async () => {
  let finish: (result: AuthResult) => void = () => {};
  vi.mocked(forgotPassword).mockReturnValueOnce(new Promise((resolve) => { finish = resolve; }));
  render(<ForgotPage />);
  expect(screen.getByRole("main")).toHaveClass("mx-auto", "max-w-md", "p-4", "md:p-8");
  expect(screen.getByRole("heading", { name: "비밀번호 찾기" }).parentElement).toHaveClass(...CARD.split(" "), "p-6");
  expect(screen.getByRole("link", { name: "TrackSync" })).toHaveAttribute("href", "/");
  expect(screen.getByText("가입한 이메일을 적으면 재설정 링크를 보내요.")).toBeVisible();
  const email = screen.getByLabelText("이메일");
  expect(email).toBeRequired();
  expect(email).toHaveAttribute("type", "email");
  expect(email).toHaveClass(...INPUT.split(" "));
  fireEvent.change(email, { target: { value: "me@example.com" } });
  const form = screen.getByRole("form", { name: "비밀번호 찾기" });
  const send = screen.getByRole("button", { name: "재설정 메일 보내기" });
  fireEvent.submit(form);
  expect(send).toBeDisabled();
  expect(forgotPassword).toHaveBeenCalledWith("me@example.com");
  await act(async () => finish({ kind: "ok" }));
  expect(screen.getByRole("status")).toHaveTextContent("가입된 이메일이라면 재설정 메일을 보냈어요");
  expect(send).toBeEnabled();
  for (const kind of ["failed", "unauthorized", "conflict", "badToken"] as const) {
    vi.mocked(forgotPassword).mockResolvedValueOnce({ kind });
    await act(async () => fireEvent.submit(form));
    expect(screen.getByRole("status")).toHaveTextContent("가입된 이메일이라면 재설정 메일을 보냈어요");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  }
  expect(screen.getByRole("link", { name: "로그인으로 돌아가기" })).toHaveAttribute("href", "/login");
});

it("shows an email validation error and permits retry", async () => {
  render(<ForgotPage />);
  fireEvent.change(screen.getByLabelText("이메일"), { target: { value: "me@example.com" } });
  vi.mocked(forgotPassword).mockResolvedValueOnce({ kind: "invalid", field: "email" });
  await act(async () => fireEvent.submit(screen.getByRole("form")));
  expect(screen.getByRole("alert")).toHaveTextContent("이메일 형식을 확인해 주세요");
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  vi.mocked(forgotPassword).mockResolvedValueOnce({ kind: "ok" });
  await act(async () => fireEvent.submit(screen.getByRole("form")));
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(screen.getByRole("status")).toBeVisible();
});
