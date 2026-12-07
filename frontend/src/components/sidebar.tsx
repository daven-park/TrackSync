"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { AudioLines, CreditCard, ListMusic, Radio } from "lucide-react";
import { Logo } from "./logo";
import { FOCUS, ICON } from "./ui";
import { UsageCard } from "./usage-card";

const CURRENT = "aria-[current=page]:bg-primary-container aria-[current=page]:font-semibold aria-[current=page]:text-on-primary-container";

export function Sidebar() {
  const pathname = usePathname();
  const onResultPage = pathname === "/jobs" || pathname.startsWith("/jobs/");

  return (
    <nav
      aria-label="주 메뉴"
      className="contents md:col-start-1 md:row-span-2 md:row-start-1 md:flex md:flex-col md:gap-6 md:border-r md:border-outline-variant md:bg-surface md:p-4"
    >
      {/* Below md the nav has no box: its two blocks are cells of the shell grid (see app-shell.tsx),
          logo in row 1 beside the top bar's account actions, menu in row 2. */}
      <div className="col-start-1 row-start-1 flex items-center bg-surface px-3 pt-3 md:p-0">
        <Logo />
      </div>
      <div className="col-span-2 row-start-2 flex gap-2 overflow-x-auto md:overflow-visible border-b border-outline-variant bg-surface p-3 md:flex-col md:gap-1 md:border-b-0 md:p-0">
        <Link
          href="/"
          aria-current={pathname === "/" ? "page" : undefined}
          className={`inline-flex items-center justify-center gap-2 md:justify-start shrink-0 rounded-lg px-3 py-2 text-center text-on-surface-variant hover:bg-surface-container hover:text-on-surface md:flex-none md:px-4 md:text-left ${CURRENT} ${FOCUS}`}
        >
          <AudioLines aria-hidden="true" className={ICON} />
          업로드 & 분석
        </Link>
        <Link
          href="/jobs"
          aria-current={onResultPage ? "page" : undefined}
          className={`inline-flex items-center justify-center gap-2 md:justify-start shrink-0 rounded-lg px-3 py-2 text-center text-on-surface-variant hover:bg-surface-container hover:text-on-surface md:flex-none md:px-4 md:text-left ${CURRENT} ${FOCUS}`}
        >
          <ListMusic aria-hidden="true" className={ICON} />
          분석 결과
        </Link>
        <Link
          href="/pricing"
          prefetch={false}
          aria-current={pathname.startsWith("/pricing") ? "page" : undefined}
          className={`inline-flex items-center justify-center gap-2 md:justify-start shrink-0 rounded-lg px-3 py-2 text-center text-on-surface-variant hover:bg-surface-container hover:text-on-surface md:flex-none md:px-4 md:text-left ${CURRENT} ${FOCUS}`}
        >
          <CreditCard aria-hidden="true" className={ICON} />
          요금제 & 멤버십
        </Link>
        <Link
          href="/monitor"
          prefetch={false}
          aria-current={pathname.startsWith("/monitor") ? "page" : undefined}
          className={`inline-flex items-center justify-center gap-2 md:justify-start shrink-0 rounded-lg px-3 py-2 text-center text-on-surface-variant hover:bg-surface-container hover:text-on-surface md:flex-none md:px-4 md:text-left ${CURRENT} ${FOCUS}`}
        >
          <Radio aria-hidden="true" className={ICON} />
          실시간 스트림 모니터
        </Link>
      </div>
      <div className="hidden md:block md:mt-auto">
        <UsageCard />
      </div>
    </nav>
  );
}
