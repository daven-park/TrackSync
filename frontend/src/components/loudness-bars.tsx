import { SEGMENT_FILL, UNCLASSIFIED_FILL, type Segment } from "@/lib/segments";

type Props = {
  values: (number | null)[];
  labels: (Segment["label"] | null)[];
  from: number;
  to: number;
  playedUntil: number | null;
  name: string;
};

export function LoudnessBars({ values, labels, from, to, playedUntil, name }: Props) {
  return (
    <svg
      role="img"
      aria-label={name}
      viewBox={`0 0 ${values.length} 100`}
      preserveAspectRatio="none"
      className="absolute inset-0 h-full w-full"
    >
      {values.map((value, i) => {
        if (value === null) return null;
        const height = Math.max(2, value);
        const label = labels[i];
        const fill = label === null ? UNCLASSIFIED_FILL : SEGMENT_FILL[label];
        const dim = playedUntil !== null && from + ((i + 1) / values.length) * (to - from) > playedUntil;
        return (
          <rect
            key={i}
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
