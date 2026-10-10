import type { Metadata } from "next";
import { Sidebar } from "@/components/sidebar";
import { Topbar } from "@/components/topbar";
import { fontVariables } from "./fonts";
import "./globals.css";

export const metadata: Metadata = {
  title: "TrackSync",
  description: "노래방송 다시보기의 셋리스트를 유튜브 댓글용 타임스탬프로",
};

/* v8 ignore start -- root <html>/<body> wrapper; RTL can't render this in
   isolation without nesting inside the test document's own html/body.
   `Sidebar` and `Topbar` carry the actual content and are unit tested directly. */
export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="ko" className={`${fontVariables} h-full antialiased`}>
      {/* One grid for both sizes. <768px: row 1 = logo + account actions, row 2 = menu, row 3 = content.
          >=768px: sidebar column spanning both rows, top bar and content stacked in the second column. */}
      <body className="grid min-h-full grid-cols-[minmax(0,1fr)_auto] grid-rows-[auto_auto_1fr] md:grid-cols-[17.5rem_minmax(0,1fr)] md:grid-rows-[auto_1fr]">
        <Sidebar />
        <Topbar />
        <div className="col-span-2 min-w-0 md:col-span-1">{children}</div>
      </body>
    </html>
  );
}
/* v8 ignore stop */
