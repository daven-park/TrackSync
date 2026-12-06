"use client";

import { Tv } from "lucide-react";
import Link from "next/link";
import { useEffect, useId, useState, type SubmitEvent } from "react";
import { fetchSettings, saveSettings, type Settings } from "@/lib/settings";
import { BUTTON_OUTLINE_SM, BUTTON_PRIMARY_SM, CARD, INPUT, LINK } from "./ui";

export function SettingsForm() {
  const id = useId();
  const [settings, setSettings] = useState<Settings | null | undefined>(undefined);
  const [url, setUrl] = useState("");
  const [sending, setSending] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const loading = settings === undefined;

  useEffect(() => {
    fetchSettings().then((found) => {
      setSettings(found);
      setUrl(found?.youtubeChannelUrl ?? "");
    });
  }, []);

  async function save(value: string | null) {
    setNotice(null);
    setError(null);
    setSending(true);
    const result = await saveSettings(value);
    setSending(false);
    if (result.kind === "ok") {
      setUrl(result.settings.youtubeChannelUrl ?? "");
      setNotice(value === null ? "채널을 지웠어요" : "채널을 저장했어요");
    } else {
      setError(result.kind === "invalid" ? "YouTube 채널 주소를 확인해 주세요" : "저장하지 못했어요. 잠시 후 다시 시도해 주세요");
    }
  }

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    void save(url);
  }

  return (
    <section aria-label="YouTube 채널" className={`${CARD} flex flex-col gap-4 p-4 md:p-6`}>
      <h2 className="flex items-center gap-2 text-lg font-semibold">
        <Tv aria-hidden="true" className="size-5 shrink-0 text-secondary" />
        YouTube 채널
      </h2>
      <p className="text-sm text-on-surface-variant">내 채널 주소를 저장하면 홈에서 최근 라이브 다시보기를 바로 골라 분석할 수 있어요.</p>
      {settings === null ? (
        <p className="text-sm text-on-surface-variant">로그인하면 설정을 바꿀 수 있어요 <Link href="/login" className={LINK}>로그인</Link></p>
      ) : (
        <form aria-label="채널 저장" className="flex flex-col gap-3" onSubmit={submit}>
          <label htmlFor={id}>채널 주소</label>
          <input id={id} className={INPUT} placeholder="https://www.youtube.com/@내채널" value={url}
            disabled={loading || sending} onChange={(event) => setUrl(event.target.value)} />
          <div className="flex flex-wrap gap-2">
            <button type="submit" className={BUTTON_PRIMARY_SM} disabled={loading || sending}>저장</button>
            <button type="button" className={BUTTON_OUTLINE_SM} disabled={!url || loading || sending} onClick={() => void save(null)}>지우기</button>
          </div>
          {notice && <p role="status" className="text-sm text-tertiary">{notice}</p>}
          {error && <p role="alert" className="text-sm text-error">{error}</p>}
        </form>
      )}
    </section>
  );
}
