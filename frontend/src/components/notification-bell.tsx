"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState, type JSX } from "react";
import { Bell } from "lucide-react";
import { formatDateTime } from "@/lib/format";
import { fetchNotifications, markAllRead, NOTIFICATION_TEXT, type NotificationList } from "@/lib/notifications";
import { BUTTON_OUTLINE_SM, CARD, FOCUS, ICON, LINK } from "./ui";

export function NotificationBell(): JSX.Element {
  const [open, setOpen] = useState(false);
  const [list, setList] = useState<NotificationList>({ unreadCount: 0, items: [] });
  const root = useRef<HTMLDivElement>(null);
  const bell = useRef<HTMLButtonElement>(null);
  const unread = list.unreadCount;

  const refresh = useCallback(async () => {
    const next = await fetchNotifications();
    if (next !== null) setList(next);
  }, []);
  const close = useCallback(() => {
    setOpen(false);
    bell.current?.focus();
  }, []);

  useEffect(() => {
    void fetchNotifications().then((next) => {
      if (next !== null) setList(next);
    });
  }, []);
  useEffect(() => {
    if (!open) return;
    function keydown(event: KeyboardEvent) {
      if (event.key === "Escape") close();
    }
    function mousedown(event: MouseEvent) {
      if (!event.composedPath().some((target) => target === root.current)) close();
    }
    document.addEventListener("keydown", keydown);
    document.addEventListener("mousedown", mousedown);
    return () => {
      document.removeEventListener("keydown", keydown);
      document.removeEventListener("mousedown", mousedown);
    };
  }, [open, close]);

  async function readAll() {
    if (await markAllRead()) {
      setList((current) => ({ unreadCount: 0, items: current.items.map((item) => ({ ...item, read: true })) }));
    }
  }

  return (
    <div ref={root} className="relative">
      <button ref={bell} type="button" aria-label={unread > 0 ? `알림 (안 읽음 ${unread}개)` : "알림"} aria-expanded={open} aria-haspopup="true"
        className={`relative ${BUTTON_OUTLINE_SM} px-2`}
        onClick={() => {
          if (open) close();
          else { setOpen(true); void refresh(); }
        }}>
        <Bell aria-hidden="true" className={ICON} />
        {unread > 0 && <span aria-hidden="true" className="absolute top-1 right-1 size-2 rounded-full bg-error" />}
      </button>
      {open && (
        <section aria-label="알림 목록" className={`fixed inset-x-4 top-16 z-50 sm:absolute sm:inset-x-auto sm:right-0 sm:top-full sm:mt-2 sm:w-80 ${CARD} p-2 shadow-lg`}>
          <div className="flex items-center justify-between px-2 py-1">
            <p className="text-sm font-semibold">알림</p>
            <button type="button" className={`text-xs ${LINK}`} disabled={unread === 0} onClick={readAll}>모두 읽음</button>
          </div>
          {list.items.length === 0 ? <p className="px-2 py-4 text-center text-sm text-on-surface-variant">아직 알림이 없어요</p> : (
            <ul className="flex max-h-96 flex-col overflow-y-auto">
              {list.items.map((item) => (
                <li key={item.id}>
                  <Link href={`/jobs/${item.jobId}`} className={`flex items-start gap-2 rounded-lg px-2 py-2 hover:bg-surface-container-low ${FOCUS}`} onClick={close}>
                    <span aria-hidden="true" className={`size-2 mt-1.5 shrink-0 rounded-full ${item.read ? "bg-transparent" : "bg-secondary"}`} />
                    <span className="flex min-w-0 flex-col">
                      <span className="text-sm font-medium text-on-surface">{NOTIFICATION_TEXT[item.kind]}</span>
                      <span className="truncate text-sm text-on-surface-variant">{item.jobTitle ?? "제목 없음"}</span>
                      <span className="text-xs text-on-surface-variant">{formatDateTime(item.createdAt)}</span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
