import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { submitInquiry, type InquiryResult } from "@/lib/inquiry";
import { InquiryForm } from "./inquiry-form";
import { BUTTON_PRIMARY, CARD, INPUT } from "./ui";

vi.mock("@/lib/inquiry", () => ({ submitInquiry: vi.fn() }));

function fillForm() {
  fireEvent.change(screen.getByLabelText("이름"), { target: { value: "김스트리머" } });
  fireEvent.change(screen.getByLabelText("이메일"), { target: { value: "me@example.com" } });
  fireEvent.change(screen.getByLabelText("문의 내용"), { target: { value: "채널 5개 문의합니다." } });
}

it("submits the fields, disables sending and clears fields after success", async () => {
  let finish: (result: InquiryResult) => void = () => {};
  vi.mocked(submitInquiry).mockReturnValueOnce(new Promise((resolve) => { finish = resolve; }));
  render(<InquiryForm />);
  const section = screen.getByRole("region", { name: "문의하기" });
  expect(section).toHaveAttribute("id", "contact");
  expect(section).toHaveClass(...CARD.split(" "), "mx-auto", "flex", "w-full", "max-w-2xl", "flex-col", "gap-4", "p-6");
  expect(within(section).getByText("Studio·엔터프라이즈 구성이나 궁금한 점을 남겨 주세요.")).toBeVisible();
  const name = screen.getByLabelText("이름");
  expect(name).toHaveClass(...INPUT.split(" "));
  expect(name).toBeRequired();
  expect(name).toHaveAttribute("maxlength", "50");
  const email = screen.getByLabelText("이메일");
  expect(email).toHaveAttribute("type", "email");
  expect(email).toBeRequired();
  const message = screen.getByLabelText("문의 내용");
  expect(message).toBeRequired();
  expect(message).toHaveAttribute("maxlength", "2000");
  expect(message).toHaveClass("min-h-32", "py-2");
  expect(message).not.toHaveClass("h-10");
  const kind = screen.getByRole("combobox", { name: "문의 종류" });
  expect(within(kind).getAllByRole("option").map((option) => [option.getAttribute("value"), option.textContent])).toEqual([
    ["studio", "Studio 플랜"], ["enterprise", "기업·엔터프라이즈"], ["other", "기타"],
  ]);
  expect(kind).toHaveValue("studio");
  fillForm();
  fireEvent.change(kind, { target: { value: "enterprise" } });
  fireEvent.change(kind, { target: { value: "other" } });
  fireEvent.change(kind, { target: { value: "unsupported" } });
  const button = screen.getByRole("button", { name: "문의 보내기" });
  expect(button).toHaveClass(...BUTTON_PRIMARY.split(" "));
  fireEvent.submit(screen.getByRole("form", { name: "문의 보내기" }));
  expect(button).toBeDisabled();
  expect(submitInquiry).toHaveBeenLastCalledWith({ name: "김스트리머", email: "me@example.com", kind: "other", message: "채널 5개 문의합니다." });
  await act(async () => finish({ kind: "ok" }));
  expect(screen.getByRole("status")).toHaveTextContent("문의를 보냈어요. 남겨 주신 이메일로 답할게요");
  expect(button).toBeEnabled();
  expect(name).toHaveValue("");
  expect(email).toHaveValue("");
  expect(message).toHaveValue("");
  expect(kind).toHaveValue("studio");
});

it("keeps entered values and shows submission or field errors", async () => {
  render(<InquiryForm />);
  fillForm();
  const form = screen.getByRole("form", { name: "문의 보내기" });
  const cases: [InquiryResult, string, string][] = [
    [{ kind: "failed" }, "문의를 보내지 못했어요. 잠시 뒤 다시 시도해 주세요", ""],
    [{ kind: "invalid", field: "email" }, "이메일 형식을 확인해 주세요", "이메일"],
    [{ kind: "invalid", field: "name" }, "이름을 1~50자로 적어 주세요", "이름"],
    [{ kind: "invalid", field: "message" }, "문의 내용을 1~2000자로 적어 주세요", "문의 내용"],
    [{ kind: "invalid", field: "kind" }, "입력값을 확인해 주세요", ""],
    [{ kind: "invalid", field: "" }, "입력값을 확인해 주세요", ""],
  ];
  for (const [result, text, field] of cases) {
    vi.mocked(submitInquiry).mockResolvedValueOnce(result);
    await act(async () => fireEvent.submit(form));
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent(text);
    expect(alert).toHaveClass("text-sm", "text-error");
    if (field) {
      const input = screen.getByLabelText(field);
      expect(input.nextElementSibling).toBe(alert);
    }
    expect(screen.getByLabelText("이메일")).toHaveValue("me@example.com");
    expect(screen.getByLabelText("이름")).toHaveValue("김스트리머");
    expect(screen.getByLabelText("문의 내용")).toHaveValue("채널 5개 문의합니다.");
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "문의 보내기" })).toBeEnabled();
  }
});
