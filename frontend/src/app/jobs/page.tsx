import { JobList } from "@/components/job-list";

export default function JobsPage() {
  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 p-4 break-keep md:p-8">
      <h1 className="text-2xl md:text-3xl font-bold tracking-tight text-on-surface">전체 작업 기록</h1>
      <JobList variant="all" />
    </main>
  );
}
