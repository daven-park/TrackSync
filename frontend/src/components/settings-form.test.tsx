import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { fetchSettings, saveSettings, type Settings } from "@/lib/settings";
import { SettingsForm } from "./settings-form";
import { BUTTON_OUTLINE_SM, BUTTON_PRIMARY_SM, CARD, INPUT } from "./ui";

vi.mock("@/lib/settings", () => ({ fetchSettings: vi.fn(), saveSettings: vi.fn() }));
afterEach(() => vi.clearAllMocks());

it("loads the channel, clears it and saves a normalized channel", async () => {
  let finish: (settings: Settings) => void = () => {};
  vi.mocked(fetchSettings).mockReturnValueOnce(new Promise((resolve) => { finish = resolve; }));
  render(<SettingsForm />);
  const input = screen.getByLabelText("채널 주소");
  expect(input).toBeDisabled();
  expect(input).toHaveClass(...INPUT.split(" "));
  expect(input).toHaveAttribute("placeholder", "https://www.youtube.com/@내채널");
  expect(screen.getByRole("region", { name: "YouTube 채널" })).toHaveClass(...CARD.split(" "), "flex", "flex-col", "gap-4", "p-4", "md:p-6");
  expect(screen.getByRole("heading", { name: "YouTube 채널" }).querySelector("svg")).toHaveClass("size-5", "shrink-0", "text-secondary");
  expect(screen.getByText("내 채널 주소를 저장하면 홈에서 최근 라이브 다시보기를 바로 골라 분석할 수 있어요.")).toHaveClass("text-sm", "text-on-surface-variant");
  await act(async () => finish({ youtubeChannelUrl: "https://www.youtube.com/@saved" }));
  expect(input).toBeEnabled();
  expect(input).toHaveValue("https://www.youtube.com/@saved");
  const clear = screen.getByRole("button", { name: "지우기" });
  expect(clear).toHaveClass(...BUTTON_OUTLINE_SM.split(" "));
  expect(clear).toHaveAttribute("type", "button");
  vi.mocked(saveSettings).mockResolvedValueOnce({ kind: "ok", settings: { youtubeChannelUrl: null } });
  await act(async () => fireEvent.click(clear));
  expect(saveSettings).toHaveBeenLastCalledWith(null);
  expect(input).toHaveValue("");
  expect(clear).toBeDisabled();
  expect(screen.getByRole("status")).toHaveTextContent("채널을 지웠어요");
  fireEvent.change(input, { target: { value: "youtube.com/@Ine_Ch" } });
  let saved: (result: Awaited<ReturnType<typeof saveSettings>>) => void = () => {};
  vi.mocked(saveSettings).mockReturnValueOnce(new Promise((resolve) => { saved = resolve; }));
  fireEvent.submit(screen.getByRole("form", { name: "채널 저장" }));
  expect(screen.getByRole("button", { name: "저장" })).toHaveClass(...BUTTON_PRIMARY_SM.split(" "));
  expect(screen.getByRole("button", { name: "저장" })).toBeDisabled();
  expect(clear).toBeDisabled();
  expect(saveSettings).toHaveBeenLastCalledWith("youtube.com/@Ine_Ch");
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  await act(async () => saved({ kind: "ok", settings: { youtubeChannelUrl: "https://www.youtube.com/@Ine_Ch" } }));
  expect(input).toHaveValue("https://www.youtube.com/@Ine_Ch");
  expect(screen.getByRole("status")).toHaveTextContent("채널을 저장했어요");
  expect(screen.getByRole("status")).toHaveClass("text-sm", "text-tertiary");
});

it("explains signed-out access and preserves the input after invalid or failed saves", async () => {
  vi.mocked(fetchSettings).mockResolvedValueOnce(null);
  const signedOut = render(<SettingsForm />);
  expect(await screen.findByText("로그인하면 설정을 바꿀 수 있어요")).toBeVisible();
  expect(screen.getByRole("link", { name: "로그인" })).toHaveAttribute("href", "/login");
  expect(screen.queryByRole("form")).not.toBeInTheDocument();
  signedOut.unmount();
  vi.mocked(fetchSettings).mockResolvedValueOnce({ youtubeChannelUrl: null });
  render(<SettingsForm />);
  await act(async () => {});
  expect(screen.getByRole("button", { name: "지우기" })).toBeDisabled();
  fireEvent.change(screen.getByLabelText("채널 주소"), { target: { value: "bad-channel" } });
  for (const [kind, message] of [["invalid", "YouTube 채널 주소를 확인해 주세요"], ["failed", "저장하지 못했어요. 잠시 후 다시 시도해 주세요"]] as const) {
    vi.mocked(saveSettings).mockResolvedValueOnce({ kind });
    await act(async () => fireEvent.submit(screen.getByRole("form")));
    expect(screen.getByRole("alert")).toHaveTextContent(message);
    expect(screen.getByRole("alert")).toHaveClass("text-sm", "text-error");
    expect(screen.getByLabelText("채널 주소")).toHaveValue("bad-channel");
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  }
});
