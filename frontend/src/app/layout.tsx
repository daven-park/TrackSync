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
      <body className="flex min-h-full flex-col md:flex-row">
        <Sidebar />
        <div className="flex min-w-0 flex-1 flex-col">
          <Topbar />
          {children}
        </div>
      </body>
    </html>
  );
}
/* v8 ignore stop */
