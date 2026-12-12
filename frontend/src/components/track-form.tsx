"use client";

import { useRef, useState, type FormEvent } from "react";
import { parseTimestamp, TIMESTAMP_FORMAT_ERROR } from "@/lib/timecode";
import { createTrack, failureMessage, type Track, type TrackCreateBody, type TrackKind } from "@/lib/tracks";
import { BUTTON_OUTLINE_SM, BUTTON_PRIMARY, CARD, INPUT } from "./ui";

export const ADD_TRACK_START_ID = "add-track-start";

type Props = {
  jobId: number;
  onAdded: (track: Track) => void;
};

// The kind toggle: the pressed button takes the accent fill, like a selected tab.
const KIND_BUTTON = `${BUTTON_OUTLINE_SM} aria-pressed:bg-primary-container aria-pressed:text-on-primary-container`;

export function TrackForm({ jobId, onAdded }: Props) {
  const [kind, setKind] = useState<TrackKind>("song");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [title, setTitle] = useState("");
  const [artist, setArtist] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const startInput = useRef<HTMLInputElement>(null);

  function clear() {
    setStart("");
    setEnd("");
    setTitle("");
    setArtist("");
  }

  function changeKind(next: TrackKind) {
    setKind(next);
    clear();
    setError(null);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    const startTime = parseTimestamp(start);
    const endTime = end.trim() === "" ? undefined : parseTimestamp(end);
    if (startTime === null || endTime === null) {
      setError(TIMESTAMP_FORMAT_ERROR);
      return;
    }
    const body: TrackCreateBody = { startTime, title: title.trim() };
    if (endTime !== undefined) body.endTime = endTime;
    if (kind === "chapter") body.kind = kind;
    if (kind === "song" && artist.trim() !== "") body.artist = artist.trim();

    setSaving(true);
    const result = await createTrack(jobId, body);
    setSaving(false);
    if (result.kind !== "ok") {
      setError(failureMessage(result));
      return;
    }
    onAdded(result.track);
    clear();
    startInput.current?.focus(); // ready for the next song
  }

  return (
    <div className="flex flex-col gap-2">
      <div role="group" aria-label="추가 종류" className="flex gap-2">
        <button
          type="button"
          aria-pressed={kind === "song"}
          disabled={saving}
          onClick={() => changeKind("song")}
          className={KIND_BUTTON}
        >
          트랙 추가
        </button>
        <button
          type="button"
          aria-pressed={kind === "chapter"}
          disabled={saving}
          onClick={() => changeKind("chapter")}
          className={KIND_BUTTON}
        >
          챕터 추가
        </button>
      </div>
      <form
        aria-label={kind === "song" ? "트랙 추가" : "챕터 추가"}
        onSubmit={submit}
        className={`grid gap-3 ${CARD} p-4 break-keep sm:grid-cols-2`}
      >
        <label className="flex flex-col gap-1 text-sm font-medium text-on-surface">
          시작 시각
          <input
            id={ADD_TRACK_START_ID}
            ref={startInput}
            required
            placeholder="00:14:32"
            value={start}
            onChange={(event) => setStart(event.target.value)}
            className={`${INPUT} font-mono tabular-nums`}
          />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium text-on-surface">
          끝 시각
          <input
            placeholder="선택"
            value={end}
            onChange={(event) => setEnd(event.target.value)}
            className={`${INPUT} font-mono tabular-nums`}
          />
        </label>
        <label className="flex flex-col gap-1 text-sm font-medium text-on-surface">
          {kind === "song" ? "곡명" : "챕터 제목"}
          <input required value={title} onChange={(event) => setTitle(event.target.value)} className={INPUT} />
        </label>
        {kind === "song" && <label className="flex flex-col gap-1 text-sm font-medium text-on-surface">
          아티스트
          <input placeholder="선택" value={artist} onChange={(event) => setArtist(event.target.value)} className={INPUT} />
        </label>}
        <button
          type="submit"
          disabled={saving}
          className={`${BUTTON_PRIMARY} sm:col-span-2`}
        >
          추가
        </button>
        {error && (
          <p role="alert" className="text-sm text-error sm:col-span-2">
            {error}
          </p>
        )}
      </form>
    </div>
  );
}
