"use client";

import { MailWarning } from "lucide-react";
import { useEffect, useState } from "react";
import { fetchMe, type Me } from "@/lib/auth";
import { resendVerification } from "@/lib/email-auth";
import { ICON, LINK } from "./ui";

export function VerifyBanner() {
  const [me, setMe] = useState<Me | null>(null);
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState<boolean | null>(null);

  useEffect(() => {
    fetchMe().then(setMe);
  }, []);

  async function resend() {
    setSent(null);
    setSending(true);
    const result = await resendVerification();
    setSent(result);
    setSending(false);
  }

  if (!me || me.emailVerified !== false) return null;

  return (
    <div role="region" aria-label="이메일 인증" className="flex flex-wrap items-center justify-between gap-2 border-b border-outline-variant bg-primary-container/25 px-4 py-2 text-sm text-on-surface md:px-8">
      <span className="inline-flex items-center gap-2">
        <MailWarning aria-hidden="true" className={ICON} />
        이메일 인증을 마치면 분석을 시작할 수 있어요
      </span>
      <button type="button" className={LINK} disabled={sending} onClick={resend}>인증 메일 다시 보내기</button>
      {sent === true && <p role="status">인증 메일을 다시 보냈어요</p>}
      {sent === false && <p role="alert">보내지 못했어요. 잠시 후 다시 시도해 주세요</p>}
    </div>
  );
}
