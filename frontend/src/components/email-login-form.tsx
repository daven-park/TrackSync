"use client";

import { Eye, EyeOff } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useId, useState, type SubmitEvent } from "react";
import { login } from "@/lib/email-auth";
import { BUTTON_PRIMARY, FOCUS, ICON, INPUT, LINK } from "./ui";

export function EmailLoginForm() {
  const router = useRouter();
  const id = useId();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(false);
  const [visible, setVisible] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSending(true);
    const result = await login(email, password, remember);
    setSending(false);
    if (result.kind === "ok") {
      router.replace("/");
      return;
    }
    setError(
      result.kind === "unauthorized"
        ? "이메일 또는 비밀번호가 맞지 않아요"
        : result.kind === "invalid"
          ? "입력값을 확인해 주세요"
          : "로그인하지 못했어요. 잠시 후 다시 시도해 주세요",
    );
  }

  return (
    <form aria-label="이메일로 로그인" className="grid gap-4" onSubmit={submit}>
      <label htmlFor={`${id}-email`}>
        이메일
        <input id={`${id}-email`} type="email" autoComplete="email" required className={INPUT}
          value={email} onChange={(event) => setEmail(event.target.value)} />
      </label>
      <div>
        <label htmlFor={`${id}-password`}>비밀번호</label>
        <div className="relative">
          <input id={`${id}-password`} type={visible ? "text" : "password"} autoComplete="current-password"
            required className={`${INPUT} pr-10`} value={password} onChange={(event) => setPassword(event.target.value)} />
          <button type="button" aria-label={visible ? "비밀번호 숨기기" : "비밀번호 보기"}
            className={`absolute right-2 top-1/2 -translate-y-1/2 ${FOCUS} rounded`} onClick={() => setVisible(!visible)}>
            {visible ? <EyeOff aria-hidden="true" className={ICON} /> : <Eye aria-hidden="true" className={ICON} />}
          </button>
        </div>
      </div>
      <div className="flex items-center justify-between gap-2 text-sm">
        <label className="inline-flex items-center gap-2">
          <input type="checkbox" className={`accent-secondary ${FOCUS}`} checked={remember}
            onChange={(event) => setRemember(event.target.checked)} />
          로그인 상태 유지
        </label>
        <Link href="/password/forgot" className={LINK}>비밀번호를 잊으셨나요?</Link>
      </div>
      <button type="submit" className={`${BUTTON_PRIMARY} w-full`} disabled={sending}>로그인</button>
      {error && <p role="alert" className="text-sm text-error">{error}</p>}
    </form>
  );
}
