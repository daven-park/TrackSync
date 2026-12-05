"use client";

import { Radio, ShieldAlert } from "lucide-react";
import { useId, useState, type SubmitEvent } from "react";
import { startMonitor } from "@/lib/monitors";
import { BUTTON_PRIMARY, CARD, ICON, INPUT } from "./ui";

export function MonitorStartForm({ onStarted }: { onStarted: () => void }) {
  const id = useId();
  const [url, setUrl] = useState("");
  const [consent, setConsent] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const disabled = !url.trim() || !consent || sending;

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (disabled) return;
    setError(null);
    setSending(true);
    const result = await startMonitor(url);
    setSending(false);
    if (result.kind === "ok") {
      onStarted();
    } else if (result.kind === "invalid") {
      setError(result.detail === "not a live stream"
        ? "지금 방송 중인 YouTube 라이브 주소를 넣어 주세요"
        : result.detail === "the stream has not started yet"
          ? "아직 시작하지 않은 방송이에요. 방송이 시작되면 다시 시도해 주세요"
          : "YouTube 라이브 주소를 확인해 주세요");
    } else if (result.kind === "busy") {
      setError("이미 녹화 중인 모니터가 있어요");
    } else if (result.kind === "unverified") {
      setError("이메일 인증을 마치면 모니터를 시작할 수 있어요");
    } else {
      setError("모니터를 시작하지 못했어요. 잠시 후 다시 시도해 주세요");
    }
  }

  return (
    <section aria-label="모니터 시작" className={`${CARD} flex flex-col gap-4 p-4 md:p-6`}>
      <h2 className="flex items-center gap-2 text-lg font-semibold">
        <Radio aria-hidden="true" className="size-5 shrink-0 text-secondary" />
        모니터 시작
      </h2>
      <p className="text-sm text-on-surface-variant">방송 중인 YouTube 라이브 주소를 넣으면 녹화하면서 노래 구간을 찾고, 방송이 끝나면 결과 화면으로 정리해요.</p>
      <form aria-label="라이브 모니터 시작" className="flex flex-col gap-3" onSubmit={submit}>
        <label htmlFor={id}>라이브 주소</label>
        <input id={id} className={INPUT} type="url" placeholder="https://www.youtube.com/watch?v=…"
          value={url} onChange={(event) => setUrl(event.target.value)} />
        <div role="note" className="flex items-start gap-3 rounded-xl border border-outline-variant bg-surface-container-low p-4 text-sm">
          <ShieldAlert aria-hidden="true" className="size-5 shrink-0 text-warning" />
          <div className="flex flex-col gap-1">
            <span className="font-medium text-on-surface">본인 방송이나 방송인에게 허락받은 방송만 모니터링하세요</span>
            <span className="text-on-surface-variant">녹화한 오디오는 분석에만 쓰고, 분석이 끝나면 지워요. 한 번에 1개, 최대 8시간까지 녹화해요.</span>
          </div>
        </div>
        <label className="inline-flex items-start gap-2 text-sm">
          <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} />
          본인 방송이거나 허락받은 방송이에요
        </label>
        <button type="submit" className={BUTTON_PRIMARY} disabled={disabled}>
          <Radio aria-hidden="true" className={ICON} />
          모니터 시작
        </button>
        {error && <p role="alert" className="text-sm text-error">{error}</p>}
      </form>
    </section>
  );
}
