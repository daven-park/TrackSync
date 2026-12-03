import { JobList } from "@/components/job-list";
import { SubmitPanel } from "@/components/submit-panel";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-6 p-4 break-keep md:p-8">
      <h1 className="text-2xl font-bold tracking-tight text-on-surface md:text-3xl">
        노래방송 다시보기의 셋리스트를 타임스탬프로
      </h1>
      <p className="text-on-surface-variant">
        링크를 붙여넣거나 파일을 올리면 노래 구간을 찾아 유튜브 댓글용 타임스탬프 목록을 만들어요.
      </p>
      <SubmitPanel />
      <JobList />
    </main>
  );
}
