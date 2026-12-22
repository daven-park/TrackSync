// Pulls a YouTube video id out of the timeline's `sourceUrl` (specs/005), which already covers every link
// shape the upload form accepts (specs/029: no new API field — the backend never needs to know the video id).
export function videoIdFromUrl(url: string | null): string | null {
  if (url === null) return null;
  let parsed: URL;
  try {
    parsed = new URL(url);
  } catch {
    return null;
  }
  if (parsed.hostname === "youtu.be") {
    const id = parsed.pathname.split("/")[1];
    return id === "" ? null : id;
  }
  if (parsed.hostname !== "youtube.com" && !parsed.hostname.endsWith(".youtube.com")) return null;
  const v = parsed.searchParams.get("v");
  if (v !== null) return v === "" ? null : v;
  const embedOrShorts = /^\/(?:embed|shorts)\/([^/]+)/.exec(parsed.pathname);
  return embedOrShorts ? embedOrShorts[1] : null;
}

export interface YtPlayer {
  seekTo(seconds: number, allowSeekAhead: boolean): void;
  playVideo(): void;
  pauseVideo(): void;
  getCurrentTime(): number;
  destroy(): void;
}

export interface YtPlayerEvent {
  data: number;
}

export interface YtPlayerOptions {
  videoId: string;
  width: string;
  height: string;
  events: {
    onReady?: (event: { target: YtPlayer }) => void;
    onStateChange?: (event: YtPlayerEvent) => void;
  };
}

// window.YT only ever needs these three things here (CLAUDE.md: no `Any` — declare only what is actually called).
declare global {
  interface Window {
    YT?: {
      Player: new (elementId: string, options: YtPlayerOptions) => YtPlayer;
      PlayerState: { PLAYING: number };
    };
    onYouTubeIframeAPIReady?: () => void;
  }
}

let apiPromise: Promise<void> | null = null;

// Loads the official IFrame Player API script once (specs/029 decision 2: no npm package). If `window.YT.Player`
// is already there (a previous load, or a test/e2e stub set it before this module ran), resolves immediately
// without touching the network.
export function loadYouTubeIframeApi(): Promise<void> {
  if (window.YT?.Player) return Promise.resolve();
  if (apiPromise) return apiPromise;
  apiPromise = new Promise((resolve) => {
    const existingReady = window.onYouTubeIframeAPIReady;
    window.onYouTubeIframeAPIReady = () => {
      existingReady?.();
      resolve();
    };
    const script = document.createElement("script");
    script.src = "https://www.youtube.com/iframe_api";
    document.head.appendChild(script);
  });
  return apiPromise;
}
