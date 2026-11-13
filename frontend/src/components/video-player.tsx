"use client";

import { useEffect } from "react";
import { loadYouTubeIframeApi } from "@/lib/youtube";

type SeekRequest = { time: number; nonce: number };

type Props = {
  videoId: string;
  seekRequest: SeekRequest | null;
  nowPlayingLabel: string | null; // null = no overlay (specs/029 R5·R6)
  onTimeUpdate: (seconds: number) => void;
};

// The YouTube IFrame Player API lives on window.YT, loaded directly (no npm package, specs/029 decision 2).
// There is at most one of these on a result page, so a fixed container id is enough.
const CONTAINER_ID = "youtube-player";

export function VideoPlayer({ videoId, nowPlayingLabel }: Props) {
  useEffect(() => {
    let cancelled = false;
    void loadYouTubeIframeApi().then(() => {
      if (cancelled || !window.YT) return;
      new window.YT.Player(CONTAINER_ID, { videoId, events: {} });
    });
    return () => {
      cancelled = true;
    };
  }, [videoId]);

  return (
    <div
      role="region"
      aria-label="영상 플레이어"
      className="relative aspect-video w-full max-w-2xl overflow-hidden rounded-2xl bg-surface-container"
    >
      <div id={CONTAINER_ID} className="h-full w-full" />
      {nowPlayingLabel !== null && (
        <p className="absolute bottom-2 left-2 rounded-lg bg-surface-container-highest px-2 py-1 text-sm font-semibold text-on-surface">
          NOW PLAYING — {nowPlayingLabel}
        </p>
      )}
    </div>
  );
}
