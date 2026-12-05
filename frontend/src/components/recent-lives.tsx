"use client";

import Link from "next/link";
import { useEffect, useState, type JSX } from "react";
import { History } from "lucide-react";
import { fetchRecentLives, type RecentLives as RecentLivesResult } from "@/lib/settings";
import { formatTimestamp } from "@/lib/timecode";
import { FOCUS, ICON, LINK } from "./ui";

export function RecentLives({ onPick, disabled }: { onPick: (url: string) => void; disabled: boolean }): JSX.Element | null {
  const [result, setResult] = useState<RecentLivesResult>();
  useEffect(() => { void fetchRecentLives().then(setResult); }, []);

  if (result?.kind === "signedOut") return null;

  return (
    <div className="flex flex-col gap-2 text-sm">
      <span className="inline-flex items-center gap-1.5 text-on-surface-variant">
        <History className={ICON} />
        최근 내 라이브
      </span>
      {!result ? (
        <span className="text-on-surface-variant">최근 라이브를 찾는 중</span>
      ) : result.kind === "noChannel" ? (
        <Link href="/settings" className={LINK}>채널을 설정하면 최근 라이브를 바로 고를 수 있어요</Link>
      ) : result.kind === "failed" ? (
        <span className="text-error">최근 라이브를 불러오지 못했어요</span>
      ) : result.items.length === 0 ? (
        <span className="text-on-surface-variant">채널에 최근 라이브 다시보기가 없어요</span>
      ) : (
        <div className="flex flex-wrap gap-2">
          {result.items.map(({ videoId, title, url, durationSeconds }) => (
            <button
              key={videoId}
              type="button"
              disabled={disabled}
              className={`inline-flex min-w-0 max-w-full items-center gap-2 rounded-full border border-outline-variant px-3 py-1 text-on-surface hover:bg-surface-container ${FOCUS} disabled:opacity-60`}
              aria-label={`${title ?? "제목 없음"} 분석하기`}
              onClick={() => onPick(url)}
            >
              <span className="truncate">{title ?? "제목 없음"}</span>
              {durationSeconds !== null && (
                <span className="shrink-0 font-mono text-xs tabular-nums text-on-surface-variant">
                  {formatTimestamp(durationSeconds, durationSeconds >= 3600)}
                </span>
              )}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
