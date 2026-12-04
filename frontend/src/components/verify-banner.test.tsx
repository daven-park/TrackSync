import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { fetchMe, type Me } from "@/lib/auth";
import { resendVerification } from "@/lib/email-auth";
import { VerifyBanner } from "./verify-banner";
import { ICON, LINK } from "./ui";

vi.mock("@/lib/auth", () => ({ fetchMe: vi.fn() }));
vi.mock("@/lib/email-auth", () => ({ resendVerification: vi.fn() }));
afterEach(() => vi.clearAllMocks());

it("shows an unverified user's banner and reports resend failure and success", async () => {
  vi.mocked(fetchMe).mockResolvedValueOnce({ id: 1, email: "me@example.com", emailVerified: false });
  render(<VerifyBanner />);
  const banner = await screen.findByRole("region", { name: "이메일 인증" });
  expect(fetchMe).toHaveBeenCalledTimes(1);
  expect(banner).toHaveClass("flex", "flex-wrap", "items-center", "justify-between", "gap-2", "border-b", "border-outline-variant", "bg-primary-container/25", "px-4", "py-2", "text-sm", "text-on-surface", "md:px-8");
  expect(screen.getByText("이메일 인증을 마치면 분석을 시작할 수 있어요")).toHaveClass("inline-flex", "items-center", "gap-2");
  expect(banner.querySelector("svg")).toHaveClass(...ICON.split(" "));
  const button = screen.getByRole("button", { name: "인증 메일 다시 보내기" });
  expect(button).toHaveAttribute("type", "button");
  expect(button).toHaveClass(...LINK.split(" "));
  vi.mocked(resendVerification).mockResolvedValueOnce(false);
  await act(async () => fireEvent.click(button));
  expect(screen.getByRole("alert")).toHaveTextContent("보내지 못했어요. 잠시 후 다시 시도해 주세요");
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  let finish: (result: boolean) => void = () => {};
  vi.mocked(resendVerification).mockReturnValueOnce(new Promise((resolve) => { finish = resolve; }));
  fireEvent.click(button);
  expect(button).toBeDisabled();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  await act(async () => finish(true));
  expect(screen.getByRole("status")).toHaveTextContent("인증 메일을 다시 보냈어요");
  expect(button).toBeEnabled();
  expect(resendVerification).toHaveBeenCalledTimes(2);
});

it.each<Me | null>([{ id: 1, email: "me@example.com", emailVerified: true }, null])(
  "does not show a banner for a verified or signed-out user (%j)",
  async (me) => {
    vi.mocked(fetchMe).mockResolvedValueOnce(me);
    const page = render(<VerifyBanner />);
    await act(async () => {});
    expect(fetchMe).toHaveBeenCalledTimes(1);
    expect(page.container).toBeEmptyDOMElement();
    expect(resendVerification).not.toHaveBeenCalled();
  },
);
