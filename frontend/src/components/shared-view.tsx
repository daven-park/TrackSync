"use client";

import Link from "next/link";
import { useEffect, useState, type JSX } from "react";
import { Copy } from "lucide-react";
import { COMMENT_FORMATS, formatComment, type CommentFormat } from "@/lib/export";
import { formatDuration } from "@/lib/format";
import { fetchSharedTimeline, type SharedResult, type SharedTimeline } from "@/lib/share";
import { formatLength, formatTimestamp, hoursFor } from "@/lib/timecode";
import { CommentPreview } from "./comment-preview";
import { CopyButton } from "./copy-button";
import { Logo } from "./logo";
import { PlatformBadge } from "./platform-badge";
import { BUTTON_PRIMARY_LG, CARD, FOCUS, LINK } from "./ui";

function SharedContent({ timeline }: { timeline: SharedTimeline }) {
  const [format, setFormat] = useState<CommentFormat>("standard");
  const { tracks, durationSeconds, sourceTitle, platform, channelName } = timeline;
  const comment = formatComment({ tracks: tracks.map((t) => ({ ...t, confidence: null })), durationSeconds, sourceTitle }, format);
  const useHours = hoursFor(durationSeconds, tracks.map((t) => t.startTime));

  return (
    <>
      <section aria-label="공유된 작업" className={`${CARD} flex flex-col gap-2 p-4 md:p-6`}>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
          {platform && <PlatformBadge platform={platform} />}
          {channelName && <span className="text-on-surface-variant">{channelName}</span>}
        </div>
        <h1 className="line-clamp-2 text-xl font-bold tracking-tight break-words text-on-surface md:text-2xl">{sourceTitle ?? "제목 없음"}</h1>
        <p className="text-sm tabular-nums text-on-surface-variant">
          총 {tracks.filter((track) => track.kind === "song").length}곡
          {durationSeconds !== null && ` · 영상 길이 ${formatDuration(durationSeconds)}`}
        </p>
      </section>
      <section aria-label="유튜브 댓글용 타임스탬프" className={`${CARD} flex flex-col gap-4 p-4 md:p-6`}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 text-lg font-semibold text-on-surface">
            <span aria-hidden="true" className="size-2 shrink-0 rounded-full bg-secondary" />
            유튜브 댓글용 타임스탬프
          </h2>
          <select aria-label="댓글 형식" value={format}
            className={`h-9 rounded-lg border border-outline-variant bg-surface-container-lowest px-2 text-sm text-on-surface ${FOCUS}`}
            onChange={(event) => {
              const selected = COMMENT_FORMATS.find((f) => f.value === event.target.value);
              if (selected) setFormat(selected.value);
            }}>
            {COMMENT_FORMATS.map(({ value, label }) => <option key={value} value={value}>{label}</option>)}
          </select>
        </div>
        <CommentPreview text={comment} />
        <CopyButton text={comment} label="전체 복사" className={BUTTON_PRIMARY_LG} icon={Copy} />
      </section>
      <section aria-label="트랙 목록" className="flex flex-col gap-3">
        {tracks.length === 0 ? (
          <p className="rounded-xl border border-dashed border-outline-variant bg-surface-container-low p-4 text-on-surface-variant">아직 정리된 트랙이 없어요</p>
        ) : (
          <ul className="flex flex-col gap-3">
            {tracks.map((track, index) => (
              <li key={`${track.startTime}-${index}`} className={`${CARD} p-4`}>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-md bg-surface-container px-2 py-0.5 font-mono text-sm tabular-nums text-secondary">{formatTimestamp(track.startTime, useHours)}</span>
                  {track.endTime !== null && <span className="font-mono text-sm tabular-nums text-on-surface-variant">{formatLength(track.endTime - track.startTime)}</span>}
                </div>
                <p className="font-semibold break-words text-on-surface">{track.kind === "chapter" ? "🎙️ " : ""}{track.title}</p>
                {track.artist && <p className="text-sm text-on-surface-variant">{track.artist}</p>}
                {track.note && <p className="text-sm italic text-on-surface-variant">{track.note}</p>}
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}

export function SharedView({ token }: { token: string }): JSX.Element {
  const [result, setResult] = useState<SharedResult | null>(null);
  useEffect(() => {
    let active = true;
    void fetchSharedTimeline(token).then((value) => { if (active) setResult(value); });
    return () => { active = false; };
  }, [token]);

  return (
    <div className="min-h-full bg-background">
      <header className="flex items-center justify-between gap-3 border-b border-outline-variant px-4 py-3 md:px-8">
        <Link href="/" className={`rounded ${FOCUS}`}><Logo /></Link>
        <p className="text-sm text-on-surface-variant">TrackSync로 정리한 타임라인</p>
      </header>
      <main className="mx-auto flex w-full max-w-3xl flex-col gap-6 p-4 break-keep md:p-8">
        {result === null ? <p className="text-on-surface-variant">불러오는 중</p>
          : result.kind === "notFound" ? (
            <div className={`${CARD} flex flex-col items-start gap-3 p-4`}>
              <p className="text-on-surface">공유가 끝났거나 없는 링크예요</p>
              <Link href="/" className={LINK}>TrackSync 홈으로</Link>
            </div>
          ) : result.kind === "failed" ? <p className="text-error">타임라인을 불러오지 못했어요</p>
            : <SharedContent timeline={result.timeline} />}
      </main>
    </div>
  );
}
