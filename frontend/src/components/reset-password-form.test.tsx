import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { resetPassword, type AuthResult } from "@/lib/email-auth";
import ResetPage from "@/app/password/reset/page";

const search = vi.hoisted(() => ({ query: "token=t" }));
vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams(search.query) }));
vi.mock("@/lib/email-auth", () => ({ resetPassword: vi.fn() }));
afterEach(() => { vi.clearAllMocks(); search.query = "token=t"; });

it("rejects mismatched passwords, reports API errors and links to login after reset", async () => {
  render(<ResetPage />);
  expect(screen.getByRole("heading", { name: "새 비밀번호 정하기" })).toBeVisible();
  const password = screen.getByLabelText("새 비밀번호");
  const confirmation = screen.getByLabelText("비밀번호 확인");
  expect(password).toBeRequired();
  expect(confirmation).toBeRequired();
  expect(password).toHaveAttribute("type", "password");
  expect(confirmation).toHaveAttribute("autocomplete", "new-password");
  fireEvent.change(password, { target: { value: "abc12345" } });
  fireEvent.change(confirmation, { target: { value: "different" } });
  const form = screen.getByRole("form", { name: "새 비밀번호 정하기" });
  await act(async () => fireEvent.submit(form));
  expect(screen.getByRole("alert")).toHaveTextContent("비밀번호가 서로 달라요");
  expect(resetPassword).not.toHaveBeenCalled();
  fireEvent.change(confirmation, { target: { value: "abc12345" } });
  const cases: [AuthResult, string][] = [
    [{ kind: "failed" }, "비밀번호를 바꾸지 못했어요. 잠시 후 다시 시도해 주세요"],
    [{ kind: "badToken" }, "링크가 만료됐거나 올바르지 않아요. 비밀번호 찾기를 다시 해 주세요"],
    [{ kind: "invalid", field: "password" }, "비밀번호는 8자 이상, 영문과 숫자를 함께 써 주세요"],
  ];
  for (const [result, message] of cases) {
    vi.mocked(resetPassword).mockResolvedValueOnce(result);
    await act(async () => fireEvent.submit(form));
    expect(screen.getByRole("alert")).toHaveTextContent(message);
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  }
  let finish: (result: AuthResult) => void = () => {};
  vi.mocked(resetPassword).mockReturnValueOnce(new Promise((resolve) => { finish = resolve; }));
  fireEvent.submit(form);
  expect(resetPassword).toHaveBeenLastCalledWith("t", "abc12345");
  expect(screen.getByRole("button", { name: "비밀번호 바꾸기" })).toBeDisabled();
  await act(async () => finish({ kind: "ok" }));
  expect(screen.getByRole("status")).toHaveTextContent("비밀번호를 바꿨어요");
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(screen.getByRole("link", { name: "로그인하기" })).toHaveAttribute("href", "/login");
});

it("immediately reports absent or empty tokens and does not submit", async () => {
  for (const query of ["", "token="]) {
    search.query = query;
    const page = render(<ResetPage />);
    expect(screen.getByRole("alert")).toHaveTextContent("링크가 만료됐거나 올바르지 않아요. 비밀번호 찾기를 다시 해 주세요");
    await act(async () => fireEvent.submit(screen.getByRole("form")));
    expect(resetPassword).not.toHaveBeenCalled();
    page.unmount();
  }
});
