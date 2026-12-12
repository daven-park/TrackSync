import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { AnchorHTMLAttributes } from "react";
import { fetchNotifications, markAllRead, NOTIFICATION_TEXT, type NotificationList } from "@/lib/notifications";
import { formatDateTime } from "@/lib/format";
import { NotificationBell } from "./notification-bell";
import { BUTTON_OUTLINE_SM, CARD, FOCUS, ICON } from "./ui";

vi.mock("@/lib/notifications", async (original) => ({ ...await original<typeof import("@/lib/notifications")>(), fetchNotifications: vi.fn(), markAllRead: vi.fn() }));
vi.mock("next/link", () => ({ default: ({ onClick, ...props }: AnchorHTMLAttributes<HTMLAnchorElement>) => <a {...props} onClick={(event) => { event.preventDefault(); onClick?.(event); }} /> }));
beforeEach(() => vi.clearAllMocks());
afterEach(() => vi.restoreAllMocks());

const list: NotificationList = {
  unreadCount: 2,
  items: [
    { id: 1, kind: "job_done", jobId: 12, jobTitle: "노래방송", createdAt: "2026-12-05T01:02:03Z", read: false },
    { id: 2, kind: "job_partial", jobId: 13, jobTitle: null, createdAt: "2026-12-05T01:02:03Z", read: false },
    { id: 3, kind: "job_failed", jobId: 14, jobTitle: "실패 작업", createdAt: "2026-12-05T01:02:03Z", read: true },
  ],
};

it("shows unread notices and marks them read", async () => {
  vi.mocked(fetchNotifications).mockResolvedValue(list);
  vi.mocked(markAllRead).mockResolvedValueOnce(false).mockResolvedValueOnce(true);
  render(<NotificationBell />);
  const bell = await screen.findByRole("button", { name: "알림 (안 읽음 2개)" });
  expect(fetchNotifications).toHaveBeenCalledTimes(1);
  expect(bell).toHaveClass("relative", ...BUTTON_OUTLINE_SM.split(" "), "px-2");
  expect(bell.querySelector("svg")).toHaveClass("lucide-bell", ...ICON.split(" "));
  expect(bell.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  expect(bell.querySelector("span")).toHaveClass("absolute", "top-1", "right-1", "size-2", "rounded-full", "bg-error");
  expect(bell).toHaveAttribute("aria-expanded", "false");
  expect(bell).toHaveAttribute("aria-haspopup", "true");
  fireEvent.click(bell);
  const panel = screen.getByRole("region", { name: "알림 목록" });
  await waitFor(() => expect(fetchNotifications).toHaveBeenCalledTimes(2));
  expect(panel).toHaveClass("fixed", "inset-x-4", "top-16", "z-50", "sm:absolute", "sm:inset-x-auto", "sm:right-0", "sm:top-full", "sm:mt-2", "sm:w-80", ...CARD.split(" "), "p-2", "shadow-lg");
  expect(bell).toHaveAttribute("aria-expanded", "true");
  const links = within(panel).getAllByRole("link");
  expect(links.map((link) => link.getAttribute("href"))).toEqual(["/jobs/12", "/jobs/13", "/jobs/14"]);
  for (const [index, item] of list.items.entries()) {
    expect(links[index]).toHaveTextContent(NOTIFICATION_TEXT[item.kind]);
    expect(links[index]).toHaveTextContent(item.jobTitle ?? "제목 없음");
    expect(links[index]).toHaveTextContent(formatDateTime(item.createdAt));
    expect(links[index]).toHaveClass(...FOCUS.split(" "));
    expect(links[index].firstElementChild).toHaveClass(item.read ? "bg-transparent" : "bg-secondary");
  }
  fireEvent.mouseDown(panel);
  fireEvent.keyDown(document, { key: "Enter" });
  expect(panel).toBeInTheDocument();
  await act(async () => fireEvent.click(within(panel).getByRole("button", { name: "모두 읽음" })));
  expect(markAllRead).toHaveBeenCalledTimes(1);
  expect(bell).toHaveAccessibleName("알림 (안 읽음 2개)");
  await act(async () => fireEvent.click(within(panel).getByRole("button", { name: "모두 읽음" })));
  expect(markAllRead).toHaveBeenCalledTimes(2);
  expect(bell).toHaveAccessibleName("알림");
  expect(bell.querySelector("span")).toBeNull();
  expect(within(panel).getByRole("button", { name: "모두 읽음" })).toBeDisabled();
  for (const link of links) expect(link.firstElementChild).toHaveClass("bg-transparent");
  fireEvent.keyDown(document, { key: "Escape" });
  expect(panel).not.toBeInTheDocument();
  expect(bell).toHaveFocus();
  fireEvent.click(bell);
  await waitFor(() => expect(fetchNotifications).toHaveBeenCalledTimes(3));
  fireEvent.click(screen.getByRole("link", { name: /노래방송/ }));
  expect(screen.queryByRole("region", { name: "알림 목록" })).not.toBeInTheDocument();
  expect(bell).toHaveFocus();
});

it("shows an empty list", async () => {
  for (const result of [{ unreadCount: 0, items: [] }, null]) {
    vi.mocked(fetchNotifications).mockResolvedValue(result);
    const { unmount } = render(<NotificationBell />);
    const bell = screen.getByRole("button", { name: "알림" });
    await act(async () => fireEvent.click(bell));
    expect(screen.getByText("아직 알림이 없어요")).toBeVisible();
    expect(screen.getByRole("button", { name: "모두 읽음" })).toBeDisabled();
    fireEvent.mouseDown(document.body);
    expect(screen.queryByRole("region", { name: "알림 목록" })).not.toBeInTheDocument();
    expect(bell).toHaveFocus();
    await act(async () => fireEvent.click(bell));
    fireEvent.click(bell);
    expect(screen.queryByRole("region", { name: "알림 목록" })).not.toBeInTheDocument();
    unmount();
  }
});
