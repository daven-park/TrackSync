"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { LogOut, Settings, Sparkles } from "lucide-react";
import { API_URL, fetchMe, type Me } from "@/lib/auth";
import { fetchServerStatus, type ServerStatus } from "@/lib/server-status";
import { ThemeToggle } from "./theme-toggle";
import { NotificationBell } from "./notification-bell";
import { BUTTON_OUTLINE_SM, BUTTON_PRIMARY_SM, FOCUS, ICON } from "./ui";

const SERVER_STATUS: Record<ServerStatus, { label: string; dot: string }> = {
  checking: { label: "분석 서버 확인 중", dot: "bg-outline" },
  connected: { label: "분석 서버 연결됨", dot: "bg-tertiary" },
  down: { label: "분석 서버에 연결할 수 없어요", dot: "bg-error" },
};

function ServerStatusBadge() {
  const [status, setStatus] = useState<ServerStatus>("checking");
  useEffect(() => { fetchServerStatus().then(setStatus); }, []);
  const appearance = SERVER_STATUS[status];
  return (
    <p data-testid="server-status" className={`hidden lg:inline-flex items-center gap-2 rounded-full border border-outline-variant bg-surface-container-low px-3 py-1 text-xs ${status === "down" ? "text-error" : "text-on-surface"}`}>
      <span aria-hidden="true" className={`size-2 rounded-full ${appearance.dot}`} />
      {appearance.label}
    </p>
  );
}

export function Topbar() {
  const router = useRouter();
  const [me, setMe] = useState<Me | null | undefined>(undefined); // undefined = still checking

  useEffect(() => {
    fetchMe().then(setMe);
  }, []);

  async function logout() {
    try {
      await fetch(`${API_URL}/auth/logout`, { method: "POST", credentials: "include" });
    } catch {
      // The login page is the right place to land whether or not the request got through.
    }
    router.push("/login");
  }

  return (
    <header className="col-start-2 row-start-1 flex items-center justify-between gap-4 bg-surface px-3 pt-3 md:h-16 md:border-b md:border-outline-variant md:px-6 md:pt-0">
      <ServerStatusBadge />
      <div className="ms-auto flex items-center gap-2 max-sm:gap-1 md:gap-3 max-sm:[&_.px-2]:px-2">
        <ThemeToggle />
        {me && (
          <>
            <Link href="/pricing" prefetch={false} aria-label="PRO 업그레이드" className={`inline-flex h-9 items-center gap-1.5 rounded-lg bg-primary-container px-3 text-sm font-semibold text-on-primary-container ${FOCUS}`}>
              <Sparkles aria-hidden="true" className={ICON} />
              <span className="hidden sm:inline">PRO 업그레이드</span>
            </Link>
            <NotificationBell />
            <Link href="/settings" aria-label="설정" className={`${BUTTON_OUTLINE_SM} px-2`}>
              <Settings className={ICON} />
            </Link>
            <div className="hidden items-center gap-2 sm:flex">
              <span aria-hidden="true" className="hidden sm:grid size-8 shrink-0 place-items-center rounded-full bg-primary-container text-sm font-semibold text-on-primary-container">{me.email[0].toUpperCase()}</span>
              <div className="hidden lg:flex flex-col leading-tight">
                <span className="text-sm text-on-surface-variant">{me.email}</span>
                <span className="text-xs text-on-surface-variant">Free 플랜</span>
              </div>
            </div>
            <button type="button" aria-label="로그아웃" onClick={logout} className={`${BUTTON_OUTLINE_SM} px-2 sm:px-3`}>
              <LogOut className={ICON} />
              <span className="hidden sm:inline">로그아웃</span>
            </button>
          </>
        )}
        {me === null && (
          <Link href="/login" className={BUTTON_PRIMARY_SM}>
            로그인
          </Link>
        )}
      </div>
    </header>
  );
}
