import { SEGMENT_FILL, UNCLASSIFIED_FILL, type Segment } from "@/lib/segments";

type Props = {
  values: (number | null)[];
  labels: (Segment["label"] | null)[];
  from: number;
  to: number;
  playedUntil: number | null;
  name: string;
  overview?: boolean;
  hoverRatio?: number | null;
};

export function LoudnessBars({ values, labels, from, to, playedUntil, name, overview = false, hoverRatio = null }: Props) {
  const hovered = hoverRatio === null ? -1 : Math.min(values.length - 1, Math.floor(hoverRatio * values.length));
  return (
    <svg
      data-waveform={overview ? "overview" : "detail"}
      role="img"
      aria-label={name}
      // Leave headroom for the 1.32x focus scale and the rounded clipping edges.
      viewBox={`0 -24 ${values.length} 148`}
      preserveAspectRatio="none"
      className="absolute inset-0 h-full w-full"
    >
      {values.map((value, i) => {
        if (value === null) return null;
        const height = Math.max(overview && i === hovered ? 32 : 2, value);
        const label = labels[i];
        const fill = label === null ? UNCLASSIFIED_FILL : SEGMENT_FILL[label];
        const dim = playedUntil !== null && from + ((i + 1) / values.length) * (to - from) > playedUntil;
        return (
          <rect
            key={i}
            data-hovered={i === hovered ? "true" : undefined}
            rx={0.24}
            ry={2}
            vectorEffect="non-scaling-stroke"
            x={i + 0.15}
            width={0.7}
            height={height}
            y={(100 - height) / 2}
            className={fill + (dim ? " opacity-50" : "")}
          />
        );
      })}
    </svg>
  );
}
