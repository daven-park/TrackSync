"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";

export function Sidebar() {
  const pathname = usePathname();
  const onResultPage = pathname.startsWith("/jobs/");

  return (
    <nav
      aria-label="주 메뉴"
      className="flex w-70 shrink-0 flex-col gap-6 border-r border-outline-variant bg-surface-container-low p-4"
    >
      <div className="flex items-center gap-3">
        <Image src="/logo.svg" alt="TrackSync" width={36} height={36} />
        <span className="text-xl font-bold text-on-surface">TrackSync</span>
      </div>
      <Link
        href="/"
        aria-current={pathname === "/" ? "page" : undefined}
        className="rounded-lg px-4 py-3 text-on-surface-variant aria-[current=page]:bg-primary aria-[current=page]:text-on-primary"
      >
        업로드 & 분석
      </Link>
      {/* No result list page exists, so this is not a link: it is only ever "current" on a result page. */}
      <span
        aria-current={onResultPage ? "page" : undefined}
        aria-disabled={onResultPage ? undefined : true}
        title={onResultPage ? undefined : "작업 목록에서 결과를 선택하세요"}
        className="rounded-lg px-4 py-3 text-on-surface-variant aria-[current=page]:bg-primary aria-[current=page]:text-on-primary aria-disabled:opacity-50"
      >
        분석 결과
      </span>
    </nav>
  );
}
