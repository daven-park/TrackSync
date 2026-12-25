import { Pause, Play } from "lucide-react";
import { ICON } from "./ui";

const bars = [
  { animationDelay: "0ms", height: "40%" },
  { animationDelay: "150ms", height: "100%" },
  { animationDelay: "300ms", height: "65%" },
];

export function TrackPlayIndicator({ state }: { state: "idle" | "playing" | "buffering" | "paused" }) {
  const colors = state === "idle"
    ? "bg-surface-container text-on-surface-variant"
    : "bg-primary-container text-on-primary-container";
  return (
    <span
      aria-hidden="true"
      data-state={state}
      className={`grid size-10 shrink-0 place-items-center rounded-lg ${colors}`}
    >
      {state === "idle" || state === "paused" ? (
        <Play className={ICON} />
      ) : (
        <>
          <span
            data-testid="equalizer"
            className="flex h-4 items-end gap-0.5 group-hover:hidden group-focus-visible:hidden [@media(hover:none)]:hidden"
          >
            {bars.map((style) => (
              <span
                key={style.animationDelay}
                style={style}
                className={`w-1 rounded-sm bg-current origin-bottom animate-equalizer motion-reduce:animate-none ${state === "buffering" ? "[animation-play-state:paused]" : ""}`}
              />
            ))}
          </span>
          <Pause className={`${ICON} hidden group-hover:block group-focus-visible:block [@media(hover:none)]:block`} />
        </>
      )}
    </span>
  );
}
