"use client";

import Link from "next/link";
import { useId, useState, type SubmitEvent } from "react";
import { signup } from "@/lib/email-auth";
import { BUTTON_PRIMARY, FOCUS, INPUT, LINK } from "./ui";

export function EmailSignupForm() {
  const id = useId();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [agreed, setAgreed] = useState(false);
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!agreed) return;
    setError(null);
    setSent(false);
    setSending(true);
    const result = await signup(email, password);
    setSending(false);
    if (result.kind === "ok") {
      setSent(true);
      setEmail("");
      setPassword("");
      return;
    }
    setError(
      result.kind === "conflict"
        ? "이미 가입된 이메일이에요. 로그인해 주세요"
        : result.kind === "invalid" && result.field === "password"
          ? "비밀번호는 8자 이상, 영문과 숫자를 함께 써 주세요"
          : result.kind === "invalid" && result.field === "email"
            ? "이메일 형식을 확인해 주세요"
            : "가입하지 못했어요. 잠시 후 다시 시도해 주세요",
    );
  }

  return (
    <form aria-label="이메일로 회원가입" className="grid gap-4" onSubmit={submit}>
      <label htmlFor={`${id}-email`}>
        이메일
        <input id={`${id}-email`} type="email" autoComplete="email" required className={INPUT}
          value={email} onChange={(event) => setEmail(event.target.value)} />
      </label>
      <div>
        <label htmlFor={`${id}-password`}>비밀번호</label>
        <input id={`${id}-password`} type="password" autoComplete="new-password" required className={INPUT}
          aria-describedby={`${id}-password-help`} value={password} onChange={(event) => setPassword(event.target.value)} />
        <p id={`${id}-password-help`} className="text-xs text-on-surface-variant">8자 이상, 영문과 숫자를 함께 써 주세요</p>
      </div>
      <label className="inline-flex items-start gap-2 text-sm">
        <input type="checkbox" required className={`accent-secondary ${FOCUS}`} checked={agreed}
          onChange={(event) => setAgreed(event.target.checked)} />
        <span><Link href="/terms" className={LINK}>이용약관</Link>과 <Link href="/privacy" className={LINK}>개인정보처리방침</Link>에 동의해요</span>
      </label>
      <button type="submit" className={`${BUTTON_PRIMARY} w-full`} disabled={!agreed || sending}>회원가입</button>
      {sent && <p role="status" className="text-sm text-tertiary">인증 메일을 보냈어요. 메일의 링크를 누르면 분석을 시작할 수 있어요</p>}
      {error && <p role="alert" className="text-sm text-error">{error}</p>}
    </form>
  );
}
