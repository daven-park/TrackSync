const PLATFORM_LABELS = { youtube: "YouTube", upload: "파일" } as const;
export type Platform = keyof typeof PLATFORM_LABELS;

export function isPlatform(value: unknown): value is Platform {
  return value === "youtube" || value === "upload";
}

export function PlatformBadge({ platform }: { platform: Platform }) {
  return (
    <span className="rounded-full border border-outline-variant px-2 py-0.5 text-xs text-on-surface-variant">
      {PLATFORM_LABELS[platform]}
    </span>
  );
}
