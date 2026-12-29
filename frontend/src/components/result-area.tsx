"use client";

import { useState } from "react";
import { ListMusic, Search } from "lucide-react";
import { formatComment, type CommentFormat } from "@/lib/export";
import type { Segment } from "@/lib/segments";
import { INITIAL_PLAYBACK, trackPressAction, type PlayerCommand } from "@/lib/player";
import { sortTracks, trackAtTime, type Track } from "@/lib/tracks";
import { CandidateSummary } from "./candidate-summary";
import { CommentPreview } from "./comment-preview";
import { CopyCard } from "./copy-card";
import { NowPlayingCard } from "./now-playing-card";
import { SegmentTimeline } from "./segment-timeline";
import { ShareCard } from "./share-card";
import { ADD_TRACK_START_ID, TrackForm } from "./track-form";
import { TrackList } from "./track-list";
import { CARD, INPUT } from "./ui";
import { VideoPlayer } from "./video-player";

type Props = {
  jobId: number;
  tracks: Track[];
  recognitionEnabled?: boolean | null;
  segments: Segment[];
  loudness?: number[] | null;
  durationSeconds: number | null;
  sourceTitle: string | null;
  videoId: string | null; // specs/029: parsed from the timeline's sourceUrl; null = no player, no empty space
  onChange: (tracks: Track[]) => void; // the new list, in the API's order
};

// The tracklist (013) and what to do with it: the comment preview and the downloads (014), plus (029) the
// YouTube player and its seek/now-playing wiring with the track list.
export function ResultArea({
  jobId,
  tracks,
  recognitionEnabled = null,
  segments,
  loudness = null,
  durationSeconds,
  sourceTitle,
  videoId,
  onChange,
}: Props) {
  const input = { tracks, durationSeconds, sourceTitle };
  const [format, setFormat] = useState<CommentFormat>("standard");
  const [query, setQuery] = useState("");
  const comment = formatComment(input, format);
  // null = playback has not started yet, so no track is "now playing" (specs/029 R6) instead of track 1 at t=0.
  const [playback, setPlayback] = useState(INITIAL_PLAYBACK);
  const [command, setCommand] = useState<PlayerCommand | null>(null);
  const nowPlaying = playback.time === null ? null : trackAtTime(tracks, playback.time, durationSeconds);

  function send(c: { kind: "seek"; seconds: number } | { kind: "pause" | "resume" }) {
    setCommand((prev) => ({ ...c, nonce: (prev?.nonce ?? 0) + 1 }));
    if (c.kind === "seek") {
      setPlayback((prev) => ({ ...prev, time: c.seconds }));
    }
  }

  function playTrack(track: Track) {
    const action = trackPressAction(track.id, nowPlaying?.id ?? null, playback.status);
    send(action === "start" ? { kind: "seek", seconds: track.startTime } : { kind: action });
  }

  function focusAddTrack() {
    const start = document.getElementById(ADD_TRACK_START_ID);
    if (!start) return;
    start.scrollIntoView({ block: "center" });
    start.focus();
  }

  return (
    <section
      aria-label="분석 결과"
      className={videoId !== null
        ? "grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] lg:items-start"
        : "flex flex-col gap-6"}
    >
      {videoId !== null && (
        <div className="flex flex-col gap-4 lg:sticky lg:top-6">
          <VideoPlayer
            videoId={videoId}
            command={command}
            onPlaybackChange={setPlayback}
          />
          <NowPlayingCard track={nowPlaying} index={nowPlaying ? tracks.indexOf(nowPlaying) + 1 : null} />
          <SegmentTimeline segments={segments} loudness={loudness} tracks={tracks} durationSeconds={durationSeconds} currentTime={playback.time} onSeek={(s) => send({ kind: "seek", seconds: s })} />
        </div>
      )}
      {videoId === null && <SegmentTimeline segments={segments} loudness={loudness} tracks={tracks} durationSeconds={durationSeconds} currentTime={null} />}
      <div
        className={`flex min-w-0 flex-col gap-6${videoId !== null
          ? " lg:sticky lg:top-6 lg:max-h-[calc(100dvh-3rem)] lg:overflow-y-auto lg:overscroll-y-contain lg:[&>*]:shrink-0"
          : ""}`}
      >
        <CopyCard text={comment} input={input} onAddTrack={focusAddTrack} format={format} onFormatChange={setFormat} />
        <ShareCard jobId={jobId} />
        <div className={`${CARD} flex flex-col gap-4 p-4 md:p-6`}>
          <h2 className="flex items-center gap-2 text-lg font-semibold text-on-surface">
            <ListMusic aria-hidden="true" className="size-5 shrink-0 text-secondary" />
            트랙 <span className="text-sm font-normal text-on-surface-variant">{tracks.length}개</span>
          </h2>
          <CandidateSummary tracks={tracks} recognitionEnabled={recognitionEnabled} />
          <div className="relative">
            <Search aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-on-surface-variant" />
            <input
              type="search"
              aria-label="트랙 검색"
              placeholder="곡명, 아티스트 검색"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              className={`${INPUT} pl-9`}
            />
          </div>
          <TrackList
            jobId={jobId}
            tracks={tracks}
            query={query}
            durationSeconds={durationSeconds}
            onChange={onChange}
            onPlay={videoId === null ? undefined : playTrack}
            nowPlayingTrackId={nowPlaying?.id ?? null}
            playbackStatus={playback.status}
          />
          <TrackForm jobId={jobId} onAdded={(track) => onChange(sortTracks([...tracks, track]))} />
        </div>
        <CommentPreview text={comment} />
      </div>
    </section>
  );
}
