"use client";

import { useEffect, useState, type JSX } from "react";
import { Copy, Link2, Link2Off, Share2 } from "lucide-react";
import { createShare, deleteShare, fetchShare, shareUrl, type ShareState } from "@/lib/share";
import { CopyButton } from "./copy-button";
import { BUTTON_OUTLINE_SM, CARD, ICON, INPUT } from "./ui";

export function ShareCard({ jobId }: { jobId: number }): JSX.Element {
  const [share, setShare] = useState<ShareState | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void fetchShare(jobId).then((result) => {
      if (!active) return;
      setShare(result);
      if (result.kind === "failed") setError("공유 링크를 불러오지 못했어요");
    });
    return () => { active = false; };
  }, [jobId]);

  async function create() {
    setBusy(true);
    setError(null);
    const result = await createShare(jobId);
    if (result.kind === "ok") setShare(result);
    else setError("공유 링크를 바꾸지 못했어요");
    setBusy(false);
  }

  async function revoke() {
    setBusy(true);
    setError(null);
    if (await deleteShare(jobId)) setShare({ kind: "ok", token: null });
    else setError("공유 링크를 바꾸지 못했어요");
    setBusy(false);
  }

  return (
    <section aria-label="공유 링크" className={`${CARD} flex flex-col gap-3 p-4 md:p-6`}>
      <h3 className="flex items-center gap-2 text-lg font-semibold text-on-surface">
        <Share2 aria-hidden="true" className="size-5 shrink-0 text-secondary" />
        공유 링크
      </h3>
      <p className="text-sm text-on-surface-variant">링크를 가진 사람은 로그인 없이 트랙 목록을 볼 수 있어요</p>
      {share === null ? (
        <p className="text-sm text-on-surface-variant">불러오는 중</p>
      ) : share.kind === "ok" ? share.token === null ? (
        <button type="button" disabled={busy} className={`${BUTTON_OUTLINE_SM} self-start`} onClick={create}>
          <Link2 aria-hidden="true" className={ICON} />
          공유 링크 만들기
        </button>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <input readOnly aria-label="공유 링크 주소" value={shareUrl(share.token)}
            className={`${INPUT} w-full min-w-0 font-mono text-sm sm:w-auto sm:flex-1`} onFocus={(event) => event.currentTarget.select()} />
          <CopyButton text={shareUrl(share.token)} label="링크 복사" className={`${BUTTON_OUTLINE_SM} shrink-0`} icon={Copy} />
          <button type="button" disabled={busy} className={`${BUTTON_OUTLINE_SM.replace("text-on-surface", "text-error")} shrink-0`} onClick={revoke}>
            <Link2Off aria-hidden="true" className={ICON} />
            공유 취소
          </button>
        </div>
      ) : null}
      {error && <p role="alert" className="text-sm text-error">{error}</p>}
    </section>
  );
}
