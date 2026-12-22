// Trust boundary (specs/028 D8, R9): a thumbnail URL comes straight from yt-dlp via the backend, unvalidated.
// Only `https://` is rendered as an <img src>; anything else (null, http://, javascript:, empty string, …) is
// treated exactly like null -- a placeholder box, never passed to the DOM as a src.
export function isHttpsUrl(value: string | null): value is string {
  return value !== null && value.startsWith("https://");
}

type Props = {
  url: string | null;
  alt: string;
  width: number;
  height: number;
  fluid?: boolean;
};

export function Thumbnail({ url, alt, width, height, fluid = false }: Props) {
  const style = fluid ? undefined : { width, height };
  if (!isHttpsUrl(url)) {
    return (
      <div
        aria-hidden="true"
        className={
          fluid
            ? "aspect-video w-full rounded-md bg-surface-container-highest"
            : "shrink-0 rounded-md bg-surface-container-highest"
        }
        style={style}
      />
    );
  }
  return (
    // Plain <img> on purpose (specs/028 D7): avoids registering next/image remotePatterns for every
    // third-party thumbnail domain we don't control.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={url}
      alt={alt}
      width={width}
      height={height}
      loading="lazy"
      style={style}
      className={
        fluid
          ? "aspect-video h-auto w-full rounded-md object-cover"
          : "shrink-0 rounded-md object-cover"
      }
    />
  );
}
