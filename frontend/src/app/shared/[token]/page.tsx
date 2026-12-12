import type { Metadata } from "next";
import { SharedView } from "@/components/shared-view";

/* v8 ignore start -- async server component: Vitest/RTL can't render it (CONTRIBUTING.md 5.6).
   `SharedView` carries the behavior and is unit tested; this route is covered by e2e. */
export const metadata: Metadata = { title: "공유된 타임라인 · TrackSync", robots: { index: false, follow: false } };
export default async function SharedPage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  return <SharedView token={token} />;
}
/* v8 ignore stop */
