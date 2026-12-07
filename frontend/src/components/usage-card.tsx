"use client";

import { useEffect, useState } from "react";
import { Gauge } from "lucide-react";
import { formatDuration } from "@/lib/format";
import { fetchMonthUsage } from "@/lib/usage";
import { CARD, ICON } from "./ui";

export function UsageCard() {
  const [monthSeconds, setMonthSeconds] = useState<number | null>(null);

  useEffect(() => {
    fetchMonthUsage().then(setMonthSeconds);
  }, []);

  if (monthSeconds === null) return null;

  return (
    <section aria-label="이번 달 사용량" className={`${CARD} flex flex-col gap-1 p-3`}>
      <p className="flex items-center gap-1.5 text-xs text-on-surface-variant">
        <Gauge className={ICON} aria-hidden="true" />
        이번 달 사용량
      </p>
      <p className="text-lg font-semibold tabular-nums text-on-surface">{formatDuration(monthSeconds)}</p>
      <p className="text-xs text-on-surface-variant">분석한 영상 길이 · 한도 없음</p>
    </section>
  );
}
