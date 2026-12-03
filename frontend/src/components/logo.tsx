import Image from "next/image";

// The mark's tile is near-black, so in dark mode it vanishes into the page. A token outline (>= 3:1 against
// the surfaces the logo sits on, see logo.test.tsx) keeps its edge visible in both themes.
export function Logo() {
  return (
    <div className="flex items-center gap-3">
      <Image
        src="/logo.svg"
        alt="TrackSync"
        width={36}
        height={36}
        className="rounded-[25%] ring-1 ring-outline"
      />
      <span className="text-lg font-bold tracking-tight text-on-surface">TrackSync</span>
    </div>
  );
}
