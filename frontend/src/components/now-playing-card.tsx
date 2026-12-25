import type { JSX } from "react";
import { AudioLines, Play } from "lucide-react";
import type { Track } from "@/lib/tracks";
import { CARD } from "./ui";

export function NowPlayingCard({ track, index }: { track: Track | null; index: number | null }): JSX.Element {
  return (
    <section aria-label="지금 재생 중" className={`${CARD} flex items-center gap-4 p-4`}>
      <span aria-hidden="true" className={`grid size-12 shrink-0 place-items-center rounded-xl ${track ? "bg-primary-container text-on-primary-container" : "bg-surface-container text-on-surface-variant"}`}>
        {track ? <AudioLines aria-hidden="true" className="size-6" /> : <Play aria-hidden="true" className="size-6" />}
      </span>
      <div className="flex min-w-0 flex-col gap-0.5">
        {track ? (
          <>
            <p className="font-mono text-xs font-semibold tracking-wide text-secondary">#{index} NOW PLAYING</p>
            <p className="truncate text-lg font-semibold text-on-surface">{track.title ?? "곡명 미확인"}</p>
            {track.artist && <p className="truncate text-sm text-on-surface-variant">{track.artist}</p>}
          </>
        ) : (
          <p className="text-sm text-on-surface-variant">트랙을 누르면 그 시각부터 재생돼요</p>
        )}
      </div>
    </section>
  );
}
