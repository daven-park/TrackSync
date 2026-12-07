"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { Sidebar } from "./sidebar";
import { Topbar } from "./topbar";
import { VerifyBanner } from "./verify-banner";

// 로그인과 공유 화면은 앱 셸 없이 그린다 (specs/025, specs/081).
const LOGIN_PATH = "/login";

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  if (pathname === LOGIN_PATH || pathname.startsWith("/shared/") || pathname.startsWith("/password/")) return <div className="flex-1">{children}</div>;

  return (
    // One grid for both sizes. <768px: row 1 = logo + account actions, row 2 = menu, row 3 = content.
    // >=768px: sidebar column spanning both rows, top bar and content stacked in the second column.
    <div className="grid flex-1 grid-cols-[minmax(0,1fr)_auto] grid-rows-[auto_auto_1fr] md:grid-cols-[17.5rem_minmax(0,1fr)] md:grid-rows-[auto_1fr]">
      <Sidebar />
      <Topbar />
      <div className="col-span-2 min-w-0 md:col-span-1"><VerifyBanner />{children}</div>
    </div>
  );
}
