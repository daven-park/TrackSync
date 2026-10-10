import { formatDuration } from "@/lib/format";
import { type Platform, PlatformBadge } from "./platform-badge";

type Props = {
  title: string | null;
  platform: Platform | null;
  durationSeconds: number | null;
};

export function ResultHeader({ title, platform, durationSeconds }: Props) {
  return (
    <header className="flex flex-col gap-2 rounded-2xl border border-outline-variant bg-surface-container-low p-4 break-keep">
      <h1 className="text-2xl font-bold break-words text-on-surface">{title ?? "제목 없음"}</h1>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        {platform && <PlatformBadge platform={platform} />}
        {durationSeconds !== null && (
          <span className="font-mono text-on-surface-variant">{formatDuration(durationSeconds)}</span>
        )}
      </div>
    </header>
  );
}
