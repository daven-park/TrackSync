"use client";

import { useEffect, useRef } from "react";
import { playerStatusFromYt, type Playback, type PlayerCommand } from "@/lib/player";
import { loadYouTubeIframeApi, type YtPlayer } from "@/lib/youtube";

type Props = {
  videoId: string;
  command: PlayerCommand | null;
  onPlaybackChange: (playback: Playback) => void;
};

// The YouTube IFrame Player API lives on window.YT, loaded directly (no npm package, specs/029 decision 2).
// There is at most one of these on a result page, so a fixed container id is enough.
const CONTAINER_ID = "youtube-player";
const POLL_MS = 500;

export function VideoPlayer({ videoId, command, onPlaybackChange }: Props) {
  const hostRef = useRef<HTMLDivElement>(null);
  const playerRef = useRef<YtPlayer | null>(null);
  const pendingSeek = useRef<Extract<PlayerCommand, { kind: "seek" }> | null>(null);
  const lastNonce = useRef<number | null>(null);

  useEffect(() => {
    let cancelled = false;
    let hasTime = false;
    let player: YtPlayer | undefined;
    let interval: ReturnType<typeof setInterval> | undefined;
    void loadYouTubeIframeApi().then(() => {
      if (cancelled || !window.YT) return;
      // YouTube replaces its target. Keep React's host intact so effect restarts can create a fresh target.
      const container = document.createElement("div");
      container.id = CONTAINER_ID;
      hostRef.current!.replaceChildren(container);
      player = new window.YT.Player(CONTAINER_ID, {
        videoId,
        width: "100%",
        height: "100%",
        events: {
          onReady: ({ target }) => {
            if (cancelled) return;
            playerRef.current = target;
            if (pendingSeek.current) {
              target.seekTo(pendingSeek.current.seconds, true);
              target.playVideo();
              pendingSeek.current = null;
            }
          },
          onStateChange: (event) => {
            if (cancelled) return;
            const status = playerStatusFromYt(event.data);
            if (status === null) return;
            clearInterval(interval);
            if (!hasTime && (status === "unstarted" || status === "cued")) {
              onPlaybackChange({ status, time: null });
              return;
            }
            const report = () => onPlaybackChange({ status, time: player!.getCurrentTime() });
            hasTime = true;
            report();
            if (status === "playing" || status === "buffering") {
              interval = setInterval(report, POLL_MS);
            }
          },
        },
      });
    });
    return () => {
      cancelled = true;
      clearInterval(interval);
      player?.destroy();
      playerRef.current = null;
      pendingSeek.current = null;
      lastNonce.current = null;
    };
  }, [videoId, onPlaybackChange]);

  useEffect(() => {
    if (command?.kind !== "seek" || command.nonce === lastNonce.current) return;
    lastNonce.current = command.nonce;
    pendingSeek.current = command;
    if (playerRef.current) {
      playerRef.current.seekTo(command.seconds, true);
      playerRef.current.playVideo();
      pendingSeek.current = null;
    }
  }, [command]);

  return (
    <div
      role="region"
      aria-label="영상 플레이어"
      className="relative aspect-video w-full overflow-hidden rounded-2xl bg-surface-container"
    >
      <div ref={hostRef} className="h-full w-full" />
    </div>
  );
}
