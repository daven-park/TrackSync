"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useId, useState, type SubmitEvent } from "react";
import { resetPassword } from "@/lib/email-auth";
import { Logo } from "./logo";
import { BUTTON_PRIMARY, CARD, INPUT, LINK } from "./ui";

const BAD_TOKEN = "링크가 만료됐거나 올바르지 않아요. 비밀번호 찾기를 다시 해 주세요";

export function ResetPasswordForm() {
  const token = useSearchParams().get("token");
  const id = useId();
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [sending, setSending] = useState(false);
  const [changed, setChanged] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const message = !token ? BAD_TOKEN : error;

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token) return;
    setError(null);
    setChanged(false);
    if (password !== confirmation) {
      setError("비밀번호가 서로 달라요");
      return;
    }
    setSending(true);
    const result = await resetPassword(token, password);
    setSending(false);
    if (result.kind === "ok") {
      setChanged(true);
      return;
    }
    setError(result.kind === "badToken" ? BAD_TOKEN : result.kind === "invalid"
      ? "비밀번호는 8자 이상, 영문과 숫자를 함께 써 주세요"
      : "비밀번호를 바꾸지 못했어요. 잠시 후 다시 시도해 주세요");
  }

  return (
    <main className="mx-auto max-w-md p-4 md:p-8">
      <div className={`${CARD} p-6`}>
        <Link href="/" aria-label="TrackSync"><Logo /></Link>
        <h1 className="text-2xl font-bold text-on-surface">새 비밀번호 정하기</h1>
        <form aria-label="새 비밀번호 정하기" className="grid gap-4" onSubmit={submit}>
          <label htmlFor={`${id}-password`}>새 비밀번호
            <input id={`${id}-password`} type="password" autoComplete="new-password" required className={INPUT}
              value={password} onChange={(event) => setPassword(event.target.value)} />
          </label>
          <label htmlFor={`${id}-confirmation`}>비밀번호 확인
            <input id={`${id}-confirmation`} type="password" autoComplete="new-password" required className={INPUT}
              value={confirmation} onChange={(event) => setConfirmation(event.target.value)} />
          </label>
          <button type="submit" className={`${BUTTON_PRIMARY} w-full`} disabled={!token || sending}>비밀번호 바꾸기</button>
          {message && <p role="alert" className="text-sm text-error">{message}</p>}
          {changed && <>
            <p role="status" className="text-sm text-tertiary">비밀번호를 바꿨어요</p>
            <Link href="/login" className={LINK}>로그인하기</Link>
          </>}
        </form>
      </div>
    </main>
  );
}
