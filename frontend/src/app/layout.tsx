import { THEME_INIT_SCRIPT } from "@/lib/theme-init";
import type { Metadata } from "next";
import { AppShell } from "@/components/app-shell";
import { fontVariables } from "./fonts";
import "./globals.css";

export const metadata: Metadata = {
  title: "TrackSync",
  description: "노래방송 다시보기의 셋리스트를 유튜브 댓글용 타임스탬프로",
};

/* v8 ignore start -- root <html>/<body> wrapper; RTL can't render this in
   isolation without nesting inside the test document's own html/body.
   `AppShell` carries the shell (sidebar, top bar, the login exception) and is unit tested directly. */
export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="ko" className={`${fontVariables} h-full antialiased`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="flex min-h-full flex-col">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
/* v8 ignore stop */
