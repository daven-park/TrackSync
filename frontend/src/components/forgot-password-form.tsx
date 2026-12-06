"use client";

import Link from "next/link";
import { useId, useState, type SubmitEvent } from "react";
import { forgotPassword } from "@/lib/email-auth";
import { Logo } from "./logo";
import { BUTTON_PRIMARY, CARD, INPUT, LINK } from "./ui";

export function ForgotPasswordForm() {
  const id = useId();
  const [email, setEmail] = useState("");
  const [sending, setSending] = useState(false);
  const [notice, setNotice] = useState<"sent" | "invalid" | null>(null);

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setNotice(null);
    setSending(true);
    const result = await forgotPassword(email);
    setSending(false);
    setNotice(result.kind === "invalid" ? "invalid" : "sent");
  }

  return (
    <main className="mx-auto max-w-md p-4 md:p-8">
      <div className={`${CARD} p-6`}>
        <Link href="/" aria-label="TrackSync"><Logo /></Link>
        <h1 className="text-2xl font-bold text-on-surface">비밀번호 찾기</h1>
        <p className="text-sm text-on-surface-variant">가입한 이메일을 적으면 재설정 링크를 보내요.</p>
        <form aria-label="비밀번호 찾기" className="grid gap-4" onSubmit={submit}>
          <label htmlFor={id}>이메일
            <input id={id} type="email" autoComplete="email" required className={INPUT}
              value={email} onChange={(event) => setEmail(event.target.value)} />
          </label>
          <button type="submit" className={`${BUTTON_PRIMARY} w-full`} disabled={sending}>재설정 메일 보내기</button>
          {notice === "sent" && <p role="status" className="text-sm text-tertiary">가입된 이메일이라면 재설정 메일을 보냈어요</p>}
          {notice === "invalid" && <p role="alert" className="text-sm text-error">이메일 형식을 확인해 주세요</p>}
        </form>
        <Link href="/login" className={LINK}>로그인으로 돌아가기</Link>
      </div>
    </main>
  );
}
