import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { createShare, deleteShare, fetchShare, shareUrl, type ShareState } from "@/lib/share";
import { ShareCard } from "./share-card";
import { BUTTON_OUTLINE_SM, INPUT } from "./ui";

vi.mock("@/lib/share", () => ({
  fetchShare: vi.fn(), createShare: vi.fn(), deleteShare: vi.fn(),
  shareUrl: vi.fn((token: string) => `https://tracksync.test/shared/${token}`),
}));

beforeEach(() => vi.clearAllMocks());
afterEach(() => vi.unstubAllGlobals());

function openShare() {
  fireEvent.click(screen.getByRole("button", { name: "공유하기" }));
}

it("creates a link and shows it", async () => {
  let finishFetch: (value: ShareState) => void = () => {};
  vi.mocked(fetchShare).mockReturnValueOnce(new Promise((resolve) => { finishFetch = resolve; }));
  let finishCreate: (value: ShareState) => void = () => {};
  vi.mocked(createShare).mockReturnValueOnce(new Promise((resolve) => { finishCreate = resolve; }));
  const { unmount } = render(<ShareCard jobId={7} />);
  expect(screen.queryByRole("region", { name: "공유 링크" })).toBeNull();
  openShare();
  expect(screen.getByText("불러오는 중")).toBeVisible();
  expect(fetchShare).toHaveBeenCalledWith(7);
  expect(screen.getByRole("region", { name: "공유 링크" })).toHaveClass("basis-full", "order-last");
  expect(screen.getByRole("heading", { name: "공유 링크", level: 3 }).querySelector('svg[aria-hidden="true"]')).toHaveClass("lucide-share-2");
  expect(screen.getByText("링크를 가진 사람은 로그인 없이 트랙 목록을 볼 수 있어요")).toBeVisible();
  await act(async () => finishFetch({ kind: "ok", token: null }));
  const create = screen.getByRole("button", { name: "공유 링크 만들기" });
  expect(create).toHaveClass(...BUTTON_OUTLINE_SM.split(" "));
  expect(create.querySelector('svg[aria-hidden="true"]')).toHaveClass("lucide-link-2");
  fireEvent.click(create);
  expect(create).toBeDisabled();
  expect(createShare).toHaveBeenCalledWith(7);
  await act(async () => finishCreate({ kind: "ok", token: "abc" }));
  const address = screen.getByRole("textbox", { name: "공유 링크 주소" });
  expect(address).toHaveValue(shareUrl("abc"));
  expect(address).toHaveAttribute("readonly");
  expect(address).toHaveClass(...INPUT.split(" "), "min-w-0", "w-full", "sm:w-auto", "sm:flex-1", "font-mono", "text-sm");
  expect(address.parentElement).toHaveClass("flex", "flex-wrap", "items-center", "gap-2");
  fireEvent.focus(address);
  expect(address).toHaveProperty("selectionStart", 0);
  expect(address).toHaveProperty("selectionEnd", shareUrl("abc").length);
  expect(screen.getByRole("button", { name: "링크 복사" }).querySelector('svg[aria-hidden="true"]')).toHaveClass("lucide-copy");
  expect(screen.getByRole("button", { name: "공유 취소" }).querySelector('svg[aria-hidden="true"]')).toHaveClass("lucide-link-2-off");
  unmount();

  vi.mocked(fetchShare).mockReturnValueOnce(new Promise((resolve) => { finishFetch = resolve; }));
  const pending = render(<ShareCard jobId={8} />);
  pending.unmount();
  await act(async () => finishFetch({ kind: "ok", token: "late" }));
});

it("keeps the create button compact and gives the url a full row on narrow screens", async () => {
  vi.mocked(fetchShare).mockResolvedValueOnce({ kind: "ok", token: null });
  vi.mocked(createShare).mockResolvedValueOnce({ kind: "ok", token: "abc" });
  render(<ShareCard jobId={7} />);
  openShare();

  const create = await screen.findByRole("button", { name: "공유 링크 만들기" });
  expect(create).toHaveClass("self-start");
  fireEvent.click(create);
  const address = await screen.findByRole("textbox", { name: "공유 링크 주소" });
  expect(address).toHaveClass("w-full", "sm:w-auto", "sm:flex-1");
  expect(address).not.toHaveClass("flex-1");
});

it("revokes the link and reports failures", async () => {
  vi.mocked(fetchShare).mockResolvedValueOnce({ kind: "ok", token: "abc" });
  let finishDelete: (value: boolean) => void = () => {};
  vi.mocked(deleteShare).mockReturnValueOnce(new Promise((resolve) => { finishDelete = resolve; }));
  const { unmount } = render(<ShareCard jobId={7} />);
  openShare();
  const revoke = await screen.findByRole("button", { name: "공유 취소" });
  expect(revoke).toHaveClass(...BUTTON_OUTLINE_SM.replace("text-on-surface", "text-error").split(" "));
  fireEvent.click(revoke);
  expect(revoke).toBeDisabled();
  expect(deleteShare).toHaveBeenCalledWith(7);
  await act(async () => finishDelete(false));
  expect(screen.getByRole("alert")).toHaveTextContent("공유 링크를 바꾸지 못했어요");
  expect(screen.getByRole("textbox", { name: "공유 링크 주소" })).toHaveValue(shareUrl("abc"));
  vi.mocked(deleteShare).mockResolvedValueOnce(true);
  fireEvent.click(revoke);
  const create = await screen.findByRole("button", { name: "공유 링크 만들기" });
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(screen.queryByRole("textbox", { name: "공유 링크 주소" })).not.toBeInTheDocument();
  vi.mocked(createShare).mockResolvedValueOnce({ kind: "failed" });
  fireEvent.click(create);
  expect(await screen.findByRole("alert")).toHaveTextContent("공유 링크를 바꾸지 못했어요");
  await waitFor(() => expect(create).toBeEnabled());
  unmount();

  vi.mocked(fetchShare).mockResolvedValueOnce({ kind: "failed" });
  render(<ShareCard jobId={8} />);
  openShare();
  expect(await screen.findByRole("alert")).toHaveTextContent("공유 링크를 불러오지 못했어요");
});

it("shares a newly confirmed link on touch devices, keeps it after cancellation and falls back to copy", async () => {
  const share = vi.fn().mockResolvedValueOnce(undefined)
    .mockRejectedValueOnce(new DOMException("Cancelled", "AbortError"))
    .mockRejectedValueOnce(new Error("Unavailable"));
  vi.stubGlobal("navigator", { share });
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  vi.mocked(fetchShare).mockResolvedValueOnce({ kind: "ok", token: null });
  vi.mocked(createShare).mockResolvedValueOnce({ kind: "ok", token: "mobile" });
  render(<ShareCard jobId={7} />);
  openShare();
  expect(createShare).not.toHaveBeenCalled();
  fireEvent.click(await screen.findByRole("button", { name: "공유 링크 만들기" }));
  await waitFor(() => expect(share).toHaveBeenCalledWith({ title: "TrackSync", url: shareUrl("mobile") }));
  openShare();
  await act(async () => openShare());
  expect(share).toHaveBeenCalledTimes(2);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(deleteShare).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "휴대폰으로 공유" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("링크를 복사");
  expect(screen.getByRole("button", { name: "링크 복사" })).toBeEnabled();
  expect(createShare).toHaveBeenCalledTimes(1);
});

it("keeps link sharing on desktop even when the browser has a share API", async () => {
  const share = vi.fn();
  vi.stubGlobal("navigator", { share });
  vi.stubGlobal("matchMedia", () => ({ matches: false }));
  vi.mocked(fetchShare).mockResolvedValueOnce({ kind: "ok", token: "existing" });
  render(<ShareCard jobId={7} />);
  await act(async () => {});
  openShare();
  expect(await screen.findByRole("textbox")).toHaveValue(shareUrl("existing"));
  expect(share).not.toHaveBeenCalled();
});
