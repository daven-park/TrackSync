"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Logo } from "./logo";
import { FOCUS } from "./ui";

const CURRENT = "aria-[current=page]:bg-primary-container aria-[current=page]:font-semibold aria-[current=page]:text-on-primary-container";

export function Sidebar() {
  const pathname = usePathname();
  const onResultPage = pathname.startsWith("/jobs/");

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
      <div className="col-span-2 row-start-2 flex gap-2 border-b border-outline-variant bg-surface p-3 md:flex-col md:gap-1 md:border-b-0 md:p-0">
        <Link
          href="/"
          aria-current={pathname === "/" ? "page" : undefined}
          className={`flex-1 rounded-lg px-3 py-2 text-center text-on-surface-variant hover:bg-surface-container hover:text-on-surface md:flex-none md:px-4 md:text-left ${CURRENT} ${FOCUS}`}
        >
          업로드 & 분석
        </Link>
        {/* No result list page exists, so this is not a link: it is only ever "current" on a result page. */}
        <span
          aria-current={onResultPage ? "page" : undefined}
          aria-disabled={onResultPage ? undefined : true}
          title={onResultPage ? undefined : "작업 목록에서 결과를 선택하세요"}
          className={`flex-1 rounded-lg px-3 py-2 text-center text-on-surface-variant md:flex-none md:px-4 md:text-left ${CURRENT} aria-disabled:opacity-50`}
        >
          분석 결과
        </span>
      </div>
    </nav>
  );
}
