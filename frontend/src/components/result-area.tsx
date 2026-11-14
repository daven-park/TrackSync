"use client";

import { useState } from "react";
import { formatComment } from "@/lib/export";
import { sortTracks, trackAtTime, type Track } from "@/lib/tracks";
import { CommentPreview } from "./comment-preview";
import { ExportButtons } from "./export-buttons";
import { TrackForm } from "./track-form";
import { TrackList } from "./track-list";
import { VideoPlayer } from "./video-player";

type Props = {
  jobId: number;
  tracks: Track[];
  durationSeconds: number | null;
  sourceTitle: string | null;
  videoId: string | null; // specs/029: parsed from the timeline's sourceUrl; null = no player, no empty space
  onChange: (tracks: Track[]) => void; // the new list, in the API's order
};

type SeekRequest = { time: number; nonce: number };

// The tracklist (013) and what to do with it: the comment preview and the downloads (014), plus (029) the
// YouTube player and its seek/now-playing wiring with the track list.
export function ResultArea({ jobId, tracks, durationSeconds, sourceTitle, videoId, onChange }: Props) {
  const input = { tracks, durationSeconds, sourceTitle };
  // null = playback has not started yet, so no track is "now playing" (specs/029 R6) instead of track 1 at t=0.
  const [currentTime, setCurrentTime] = useState<number | null>(null);
  const [seekRequest, setSeekRequest] = useState<SeekRequest | null>(null);
  const nowPlaying = currentTime === null ? null : trackAtTime(tracks, currentTime, durationSeconds);

  return (
    <section
      aria-label="분석 결과"
      className="flex flex-col gap-4 rounded-2xl border border-outline-variant bg-surface-container-low p-4 break-keep"
    >
      <h2 className="text-xl font-bold text-on-surface">트랙</h2>
      {videoId !== null && (
        <VideoPlayer
          videoId={videoId}
          seekRequest={seekRequest}
          nowPlayingLabel={nowPlaying && (nowPlaying.title ?? "미정")}
          onTimeUpdate={setCurrentTime}
        />
      )}
      <TrackForm jobId={jobId} onAdded={(track) => onChange(sortTracks([...tracks, track]))} />
      <TrackList
        jobId={jobId}
        tracks={tracks}
        durationSeconds={durationSeconds}
        onChange={onChange}
        onPlay={
          videoId === null
            ? undefined
            : (track) => setSeekRequest((prev) => ({ time: track.startTime, nonce: (prev?.nonce ?? 0) + 1 }))
        }
        nowPlayingTrackId={nowPlaying?.id ?? null}
      />
      <CommentPreview text={formatComment(input)} />
      <ExportButtons input={input} />
    </section>
  );
}
