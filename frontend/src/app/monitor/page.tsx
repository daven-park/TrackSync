import { MonitorBoard } from "@/components/monitor-board";

export default function MonitorPage() {
  return (
    <main className="mx-auto flex w-full max-w-4xl flex-col gap-6 p-4 break-keep md:p-8">
      <h1 className="text-2xl font-bold text-on-surface">실시간 스트림 모니터</h1>
      <p className="text-on-surface-variant">유튜브 라이브를 녹화하면서 노래 구간을 찾고, 방송이 끝나면 결과 화면으로 정리해요.</p>
      <MonitorBoard />
    </main>
  );
}
