"use client";

import { useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Pencil, Trash2 } from "lucide-react";
import type { Playback } from "@/lib/player";
import { formatLength, formatTimestamp, parseTimestamp, TIMESTAMP_FORMAT_ERROR, hoursFor } from "@/lib/timecode";
import { confirmTrackSuggestion, deleteTrack, failureMessage, matchesTrackQuery, sortTracks, type Track, type TrackSuggestion, type TrackUpdateBody, updateTrack } from "@/lib/tracks";
import { TrackPlayIndicator } from "./track-play-indicator";
import { BUTTON_OUTLINE_SM, BUTTON_PRIMARY_SM, CARD, FOCUS, ICON, INPUT } from "./ui";

type Props = {
  jobId: number;
  tracks: Track[]; // already in the API's order: start time, then id
  durationSeconds: number | null;
  onChange: (tracks: Track[]) => void; // the new list, in the API's order
  onPlay?: (track: Track) => void; // specs/029: given only when a video player exists
  nowPlayingTrackId?: number | null;
  playbackStatus?: Playback["status"];
  query?: string;
};

// What the edit form shows, one string per input.
type Draft = { start: string; end: string; title: string; artist: string; note: string };

function draftOf(track: Track, useHours: boolean): Draft {
  return {
    start: formatTimestamp(track.startTime, useHours),
    end: track.endTime === null ? "" : formatTimestamp(track.endTime, useHours),
    title: track.title ?? "",
    artist: track.artist ?? "",
    note: track.note ?? "",
  };
}

// The PATCH body: only the inputs that differ from `before`, so a key that is left out stays as it is (specs/012).
// Emptying the end time or the artist sends null. Null for a time that does not parse.
function changesOf(before: Draft, after: Draft): TrackUpdateBody | null {
  const body: TrackUpdateBody = {};
  if (after.start !== before.start) {
    const startTime = parseTimestamp(after.start);
    if (startTime === null) return null;
    body.startTime = startTime;
  }
  if (after.end !== before.end) {
    const endTime = after.end.trim() === "" ? undefined : parseTimestamp(after.end);
    if (endTime === null) return null;
    body.endTime = endTime ?? null;
  }
  if (after.title !== before.title) body.title = after.title.trim();
  if (after.artist !== before.artist) body.artist = after.artist.trim() || null;
  if (after.note !== before.note) body.note = after.note.trim() || null;
  return body;
}

const BUTTON = BUTTON_OUTLINE_SM;
const DELETE_BUTTON = BUTTON_OUTLINE_SM.replace("text-on-surface", "text-error"); // one text color per element, see ui.ts

type RowProps = {
  jobId: number;
  track: Track;
  useHours: boolean;
  onSaved: (track: Track) => void;
  onDeleted: () => void;
  onPlay?: (track: Track) => void;
  nowPlaying: boolean;
  playbackStatus: Playback["status"];
};

type SuggestionProps = {
  jobId: number;
  trackId: number;
  suggestions: TrackSuggestion[];
  onSaved: (track: Track) => void;
};

function SongSuggestions({ jobId, trackId, suggestions, onSaved }: SuggestionProps) {
  const [selected, setSelected] = useState("");
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState(false);

  async function confirm(event: FormEvent) {
    event.preventDefault();
    setFailed(false);
    setSaving(true);
    const result = await confirmTrackSuggestion(jobId, trackId, selected);
    setSaving(false);
    if (result.kind === "ok") {
      onSaved(result.track);
    } else {
      setFailed(true);
    }
  }

  return (
    <details className="basis-full rounded-lg border border-outline-variant bg-surface-container-low p-3">
      <summary className={`w-fit cursor-pointer rounded-sm text-sm font-semibold text-secondary ${FOCUS}`}>
        추천 곡 {suggestions.length}개
      </summary>
      <form onSubmit={confirm} className="mt-3 grid gap-2">
        <fieldset disabled={saving} className="grid min-w-0 gap-2">
          <legend className="sr-only">추천 곡 선택</legend>
          {suggestions.map((song) => (
            <label key={song.id} className="flex min-w-0 cursor-pointer items-start gap-2 rounded-lg border border-outline-variant px-2 py-2">
              <input
                className={`mt-1 accent-secondary ${FOCUS}`}
                type="radio"
                name="suggestion"
                checked={selected === song.id}
                onChange={() => setSelected(song.id)}
              />
              <span className={`min-w-0 break-words${song.lowConfidence ? " opacity-60" : ""}`}>
                <span className="block font-medium text-on-surface">{song.title}</span>
                <span className="block text-sm text-on-surface-variant">{song.artist}</span>
                {typeof song.score === "number" && (
                  <span className="block text-xs text-on-surface-variant">
                    점수 {song.score.toFixed(2)}{song.lowConfidence && " · 확신 낮음"}
                  </span>
                )}
              </span>
            </label>
          ))}
        </fieldset>
        <button type="submit" disabled={!selected || saving}
          className={`w-fit ${BUTTON_PRIMARY_SM}`}>
          선택한 곡 확정
        </button>
        {failed && <p role="alert" className="text-sm text-error">추천 곡을 확정하지 못했어요</p>}
      </form>
    </details>
  );
}

function TrackRow({ jobId, track, useHours, onSaved, onDeleted, onPlay, nowPlaying, playbackStatus }: RowProps) {
  const [draft, setDraft] = useState<Draft | null>(null); // null = not editing
  const [returnFocus, setReturnFocus] = useState<"edit" | "delete" | null>(null); // the button that opened the form or the question takes focus back
  const [confirming, setConfirming] = useState(false); // asking whether to delete
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const name = track.title ?? "제목 없음"; // what the buttons and the form are called; the row itself shows the badge

  async function save(event: FormEvent) {
    event.preventDefault();
    setError(null);
    const body = draft && changesOf(draftOf(track, useHours), draft);
    if (!body) {
      setError(TIMESTAMP_FORMAT_ERROR);
      return;
    }
    setSaving(true);
    const result = await updateTrack(jobId, track.id, body);
    setSaving(false);
    if (result.kind !== "ok") {
      setError(failureMessage(result));
      return;
    }
    onSaved(result.track);
    close();
  }

  function closeConfirm() {
    if (deleting) return;
    setConfirming(false);
    setDeleteError(null);
    setReturnFocus("delete");
  }

  async function remove() {
    if (deleting) return;
    setDeleteError(null);
    setDeleting(true);
    if (await deleteTrack(jobId, track.id)) {
      onDeleted();
      return;
    }
    setDeleting(false);
    setDeleteError("트랙을 삭제하지 못했어요");
  }

  function close() {
    setDraft(null);
    setError(null);
    setReturnFocus("edit");
  }

  if (draft) {
    const input = (key: keyof Draft, label: string, mono = false) => (
      <input
        autoFocus={key === "start"}
        aria-label={label}
        value={draft[key]}
        onChange={(event) => setDraft({ ...draft, [key]: event.target.value })}
        className={mono ? `${INPUT} font-mono tabular-nums` : INPUT}
      />
    );
    return (
      <form
        aria-label={`${name} 편집`}
        onSubmit={save}
        onKeyDown={(event) => {
          if (event.key === "Escape") close();
        }}
        className="grid gap-2 sm:grid-cols-2"
      >
        {input("start", "시작 시각", true)}
        {input("end", "끝 시각", true)}
        {input("title", track.kind === "chapter" ? "챕터 제목" : "곡명")}
        {track.kind === "song" && input("artist", "아티스트")}
        {input("note", "메모")}
        <div className="flex gap-2 sm:col-span-2">
          <button
            type="submit"
            disabled={saving}
            className={BUTTON_PRIMARY_SM}
          >
            저장
          </button>
          <button type="button" onClick={close} className={BUTTON}>
            취소
          </button>
        </div>
        {error && (
          <p role="alert" className="text-error sm:col-span-2">
            {error}
          </p>
        )}
      </form>
    );
  }

  const state = nowPlaying && (playbackStatus === "playing" || playbackStatus === "buffering" || playbackStatus === "paused")
    ? playbackStatus
    : "idle";
  const playing = state === "playing" || state === "buffering";
  const action = playing ? "일시정지" : state === "paused" ? "이어서 재생" : "재생";
  const top = track.suggestions?.[0];

  // specs/029: the row plays the track when clicked, unless no player exists (no onPlay given).
  const playProps = onPlay
    ? {
        role: "button" as const,
        tabIndex: 0,
        "aria-label": `${name} ${action}`,
        onClick: () => onPlay(track),
        onKeyDown: (event: KeyboardEvent<HTMLDivElement>) => {
          if (event.key !== "Enter" && event.key !== " ") return;
          event.preventDefault();
          onPlay(track);
        },
      }
    : {};

  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      {/* specs/029: this block (not the action buttons beside it) is the clickable "play" target — role="button"
          cannot wrap other buttons without breaking their accessibility, so it stays off the outer row. */}
      <div
        {...playProps}
        className={`flex min-w-0 flex-1 items-start gap-3 ${onPlay ? `group cursor-pointer rounded-lg ${FOCUS}` : ""}`}
      >
        {onPlay && <TrackPlayIndicator state={state} />}
        <div className="flex min-w-0 flex-col gap-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-md bg-surface-container px-2 py-0.5 font-mono text-sm tabular-nums text-secondary">{formatTimestamp(track.startTime, useHours)}</span>
            {track.endTime !== null && (
              <span className="font-mono text-sm tabular-nums text-on-surface-variant">
                {formatLength(track.endTime - track.startTime)}
              </span>
            )}
            {track.method === "segment" && track.kind === "song" && (
              <span className="rounded-md border border-outline-variant px-1.5 py-0.5 text-xs font-semibold text-tertiary">
                가창 감지
              </span>
            )}
            {playing && <span className="text-sm font-semibold text-secondary">재생 중</span>}
            {state === "paused" && <span className="text-sm font-semibold text-on-surface-variant">일시정지됨</span>}
          </div>
          {track.title === null ? (
            top ? (
              <div className={`flex min-w-0 flex-col gap-1${top.lowConfidence ? " opacity-60" : ""}`}>
                <p className="flex min-w-0 flex-wrap items-center gap-2">
                  <span className="w-fit shrink-0 rounded-full border border-secondary px-2 py-0.5 text-xs font-semibold break-keep text-secondary">추천</span>
                  <span className="min-w-0 font-semibold break-words text-on-surface">{top.title}</span>
                </p>
                <p className="text-sm break-words text-on-surface-variant">{top.artist}</p>
                {typeof top.score === "number" && (
                  <p className="text-xs text-on-surface-variant">
                    <span className="whitespace-nowrap">점수 {top.score.toFixed(2)}</span>
                    {top.lowConfidence && <span className="whitespace-nowrap"> · 확신 낮음</span>}
                  </p>
                )}
              </div>
            ) : (
              <p className="w-fit rounded-full border border-secondary px-2 py-0.5 text-xs font-semibold break-keep text-secondary">
                곡명 미확인
              </p>
            )
          ) : (
            <p className="font-semibold break-words text-on-surface">{track.kind === "chapter" && "🎙️ "}{track.title}</p>
          )}
          {track.artist && <p className="text-sm break-words text-on-surface-variant">{track.artist}</p>}
          {track.note && <p className="text-sm italic break-words text-on-surface-variant">{track.note}</p>}
        </div>
      </div>
      {confirming ? (
        <div
          key="confirm" // a different key so the buttons are new elements and autoFocus runs
          role="group"
          aria-label={`${name} 삭제 확인`}
          onKeyDown={(event) => {
            if (event.key === "Escape") closeConfirm();
          }}
          className="flex shrink-0 items-center gap-2"
        >
          <span className="text-on-surface">삭제할까요?</span>
          <button type="button" aria-disabled={deleting} onClick={remove} className={`${DELETE_BUTTON} aria-disabled:opacity-50`}>
            삭제
          </button>
          <button
            type="button"
            autoFocus
            aria-disabled={deleting}
            onClick={closeConfirm}
            className={`${BUTTON} aria-disabled:opacity-50`}
          >
            취소
          </button>
        </div>
      ) : (
        <div key="actions" className="flex shrink-0 gap-2">
          <button
            type="button"
            autoFocus={returnFocus === "edit"}
            aria-label={`${name} 수정`}
            onClick={() => {
              setReturnFocus(null);
              setDraft(draftOf(track, useHours));
            }}
            className={BUTTON}
          >
            <Pencil aria-hidden="true" className={ICON} />
          </button>
          <button
            type="button"
            autoFocus={returnFocus === "delete"}
            aria-label={`${name} 삭제`}
            onClick={() => {
              setReturnFocus(null);
              setConfirming(true);
            }}
            className={DELETE_BUTTON}
          >
            <Trash2 aria-hidden="true" className={ICON} />
          </button>
        </div>
      )}
      {track.suggestions && track.suggestions.length > 0 && (
        <SongSuggestions jobId={jobId} trackId={track.id} suggestions={track.suggestions} onSaved={onSaved} />
      )}
      {deleteError && (
        <p role="alert" className="basis-full text-error">
          {deleteError}
        </p>
      )}
    </div>
  );
}

export function TrackList({ jobId, tracks, durationSeconds, onChange, onPlay, nowPlayingTrackId = null, playbackStatus = "loading", query = "" }: Props) {
  const useHours = hoursFor(
    durationSeconds,
    tracks.map((track) => track.startTime),
  );
  const section = useRef<HTMLElement>(null);
  const matchingTracks = tracks.filter((track) => matchesTrackQuery(track, query));
  return (
    <section ref={section} aria-label="트랙 목록" tabIndex={-1} className="break-keep">
      {tracks.length === 0 ? (
        <p className="rounded-xl border border-dashed border-outline-variant bg-surface-container-low p-4 text-on-surface-variant">
          아직 트랙이 없어요. 곡이 시작한 시각과 곡명을 넣어 추가해 보세요.
        </p>
      ) : matchingTracks.length === 0 ? (
        <p className="rounded-xl border border-dashed border-outline-variant bg-surface-container-low p-4 text-on-surface-variant">
          검색과 맞는 트랙이 없어요
        </p>
      ) : (
        <ul className="flex max-h-[65dvh] flex-col gap-3 overflow-y-auto overscroll-y-contain p-1">
          {matchingTracks.map((track) => (
            <li
              key={track.id}
              className={nowPlayingTrackId === track.id
                ? `${CARD.replace("border-outline-variant", "border-secondary").replace("bg-surface-container-lowest", "bg-primary-container/25")} p-4`
                : `${CARD} p-4 hover:bg-surface-container-low`}
            >
              <TrackRow
                jobId={jobId}
                track={track}
                useHours={useHours}
                onSaved={(saved) => onChange(sortTracks(tracks.map((t) => (t.id === saved.id ? saved : t))))}
                onDeleted={() => {
                  section.current?.focus(); // the row that had focus is about to go
                  onChange(tracks.filter((t) => t.id !== track.id));
                }}
                onPlay={onPlay}
                nowPlaying={nowPlayingTrackId === track.id}
                playbackStatus={playbackStatus}
              />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
