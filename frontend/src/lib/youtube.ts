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
    const id = parsed.pathname.slice(1);
    return id === "" ? null : id;
  }
  if (!parsed.hostname.endsWith("youtube.com")) return null;
  const v = parsed.searchParams.get("v");
  if (v !== null) return v === "" ? null : v;
  const embedOrShorts = /^\/(?:embed|shorts)\/([^/]+)/.exec(parsed.pathname);
  return embedOrShorts ? embedOrShorts[1] : null;
}
