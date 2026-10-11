import { sortTracks, type Track } from "@/lib/tracks";
import { TrackForm } from "./track-form";
import { TrackList } from "./track-list";

type Props = {
  jobId: number;
  tracks: Track[];
  durationSeconds: number | null;
  onChange: (tracks: Track[]) => void; // the new list, in the API's order
};

// The tracklist (013); 014 adds the export.
export function ResultArea({ jobId, tracks, durationSeconds, onChange }: Props) {
  return (
    <section
      aria-label="분석 결과"
      className="flex flex-col gap-4 rounded-2xl border border-outline-variant bg-surface-container-low p-4 break-keep"
    >
      <h2 className="text-xl font-bold text-on-surface">트랙</h2>
      <TrackForm jobId={jobId} onAdded={(track) => onChange(sortTracks([...tracks, track]))} />
      <TrackList jobId={jobId} tracks={tracks} durationSeconds={durationSeconds} onChange={onChange} />
    </section>
  );
}
