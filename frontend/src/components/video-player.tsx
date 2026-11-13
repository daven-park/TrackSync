"use client";

import { useEffect, useRef } from "react";
import { loadYouTubeIframeApi, type YtPlayer } from "@/lib/youtube";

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
const POLL_MS = 500;

export function VideoPlayer({ videoId, seekRequest, nowPlayingLabel, onTimeUpdate }: Props) {
  const playerRef = useRef<YtPlayer | null>(null);

  useEffect(() => {
    let cancelled = false;
    let interval: ReturnType<typeof setInterval> | undefined;
    void loadYouTubeIframeApi().then(() => {
      if (cancelled || !window.YT) return;
      const player = new window.YT.Player(CONTAINER_ID, {
        videoId,
        events: {
          onStateChange: (event) => {
            clearInterval(interval);
            if (event.data !== window.YT?.PlayerState.PLAYING) return;
            interval = setInterval(() => onTimeUpdate(player.getCurrentTime()), POLL_MS);
          },
        },
      });
      playerRef.current = player;
    });
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [videoId, onTimeUpdate]);

  useEffect(() => {
    if (!seekRequest) return;
    playerRef.current?.seekTo(seekRequest.time, true);
    playerRef.current?.playVideo();
  }, [seekRequest]);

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
