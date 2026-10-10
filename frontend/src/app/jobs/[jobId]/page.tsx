import { notFound } from "next/navigation";
import { JobView } from "@/components/job-view";

/* v8 ignore start -- async server component: Vitest/RTL can't render it (CONTRIBUTING.md 5.6).
   `JobView` carries the behavior and is unit tested; this route check is covered by e2e. */
export default async function JobPage({ params }: { params: Promise<{ jobId: string }> }) {
  const { jobId } = await params;
  if (!/^[1-9]\d*$/.test(jobId) || !Number.isSafeInteger(Number(jobId))) notFound();
  return <JobView jobId={Number(jobId)} />;
}
/* v8 ignore stop */
