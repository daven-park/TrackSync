import { AnalysisModelCard } from "@/components/analysis-model-card";
import { HomeHeader } from "@/components/home-header";
import { JobList } from "@/components/job-list";
import { SubmitPanel } from "@/components/submit-panel";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-8 p-4 break-keep md:p-8">
      <HomeHeader>
        <h1 className="text-3xl md:text-5xl font-bold tracking-tight leading-tight text-on-surface">
          유튜브 라이브 다시보기에서 부른 곡의{" "}<br />
          <span className="text-secondary">타임라인</span>을 자동으로 정리하세요
        </h1>
        <p className="max-w-3xl text-base md:text-lg text-on-surface-variant">
          링크를 붙여넣거나 파일을 올리면 노래 구간을 찾아 유튜브 댓글·챕터에 바로 붙여넣을 수 있는 타임스탬프 목록을 만들어요.
        </p>
      </HomeHeader>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] lg:items-start">
        <SubmitPanel />
        <AnalysisModelCard />
      </div>
      <JobList />
    </main>
  );
}
