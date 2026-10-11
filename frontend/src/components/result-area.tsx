import { formatComment } from "@/lib/export";
import { sortTracks, type Track } from "@/lib/tracks";
import { CommentPreview } from "./comment-preview";
import { ExportButtons } from "./export-buttons";
import { TrackForm } from "./track-form";
import { TrackList } from "./track-list";

type Props = {
  jobId: number;
  tracks: Track[];
  durationSeconds: number | null;
  sourceTitle: string | null;
  onChange: (tracks: Track[]) => void; // the new list, in the API's order
};

// The tracklist (013) and what to do with it: the comment preview and the downloads (014).
export function ResultArea({ jobId, tracks, durationSeconds, sourceTitle, onChange }: Props) {
  const input = { tracks, durationSeconds, sourceTitle };
  return (
    <section
      aria-label="분석 결과"
      className="flex flex-col gap-4 rounded-2xl border border-outline-variant bg-surface-container-low p-4 break-keep"
    >
      <h2 className="text-xl font-bold text-on-surface">트랙</h2>
      <TrackForm jobId={jobId} onAdded={(track) => onChange(sortTracks([...tracks, track]))} />
      <TrackList jobId={jobId} tracks={tracks} durationSeconds={durationSeconds} onChange={onChange} />
      <CommentPreview text={formatComment(input)} />
      <ExportButtons input={input} />
    </section>
  );
}
