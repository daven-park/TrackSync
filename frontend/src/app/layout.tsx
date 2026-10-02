import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import Link from "next/link";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "setlister",
  description: "Setlist extraction from music streamer VODs",
};

export function Nav() {
  return (
    <nav className="border-b p-4 text-sm">
      <Link href="/" className="mr-4">
        Song Catalog
      </Link>
      <Link href="/login">계정</Link>
    </nav>
  );
}

/* v8 ignore start -- root <html>/<body> wrapper; RTL can't render this in
   isolation without nesting inside the test document's own html/body.
   `Nav` above carries the actual content and is unit tested directly. */
export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">
        <Nav />
        {children}
      </body>
    </html>
  );
}
/* v8 ignore stop */
