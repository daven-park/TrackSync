"use client";

import { AudioWaveform, Copy, Share2, LogIn, UserPlus } from "lucide-react";
import { EmailLoginForm } from "@/components/email-login-form";
import { EmailSignupForm } from "@/components/email-signup-form";
import Image from "next/image";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { Logo } from "@/components/logo";
import { API_URL, fetchMe, type Me } from "@/lib/auth";
import { BUTTON_OUTLINE, CARD, FOCUS, ICON } from "@/components/ui";

// What the backend's `/login?error=<code>` redirects mean for the user (specs/031 contract); other codes show nothing.
const LOGIN_ERRORS = new Map([
  ["invalid_token", "인증 링크가 만료됐거나 올바르지 않아요. 로그인 뒤 인증 메일을 다시 보내 주세요"],
  [
    "not_configured",
    "이 서버에는 Google 로그인이 아직 설정되지 않았어요. README의 '로컬 Google 로그인' 순서대로 설정해 주세요.",
  ],
  ["denied", "로그인을 취소했어요. 다시 시도하려면 아래 버튼을 눌러 주세요."],
  ["failed", "로그인하지 못했어요. 잠시 후 다시 시도해 주세요."],
]);

// `useSearchParams` needs a Suspense boundary for the static build.
export default function LoginPage() {
  return (
    <Suspense>
      <LoginContent />
    </Suspense>
  );
}

function LoginContent() {
  const router = useRouter();
  const params = useSearchParams();
  const error = params.get("error");
  const verified = params.get("verified") === "1";
  const [tab, setTab] = useState<"login" | "signup">("login");
  const errorMessage = (error !== null && LOGIN_ERRORS.get(error)) || null;
  const [me, setMe] = useState<Me | null | undefined>(undefined); // undefined = still checking

  useEffect(() => {
    fetchMe().then((found) => {
      if (found) router.replace("/");
      setMe(found);
    });
  }, [router]);

  if (me) return null;

  return (
    <main className="mx-auto grid w-full max-w-5xl gap-6 p-4 break-keep md:grid-cols-2 md:p-8">
      <section className="flex flex-col gap-6 rounded-xl bg-surface-container-low p-6 md:p-10">
        <span aria-hidden="true" className="h-1 w-12 rounded-full bg-primary-container" />
        <Logo />
        <h1 className="text-2xl font-bold tracking-tight text-on-surface md:text-3xl">
          노래방송 다시보기 타임스탬프, 직접 받아 적지 마세요
        </h1>
        <p className="text-on-surface-variant">
          영상 링크나 파일을 올리면 노래 구간을 찾고, 유튜브 댓글에 바로 붙여넣을 수 있는 타임스탬프 목록을 만들어요.
        </p>
        <ul className="grid gap-3 sm:grid-cols-3">
          {[
            { icon: AudioWaveform, title: "노래 구간 자동 감지", description: "토크·BGM과 나눠 노래 구간만 찾아요" },
            { icon: Copy, title: "댓글 형식 4종", description: "유튜브 댓글에 바로 붙여넣어요" },
            { icon: Share2, title: "공유 링크", description: "로그인 없이 볼 수 있게 보내요" },
          ].map((feature) => (
            <li key={feature.title} className={`${CARD} p-4`}>
              <feature.icon aria-hidden="true" className={`${ICON} text-secondary`} />
              <p className="text-sm font-semibold">{feature.title}</p>
              <p className="text-xs text-on-surface-variant">{feature.description}</p>
            </li>
          ))}
        </ul>
      </section>
      <section className={`flex flex-col justify-center gap-6 ${CARD} p-6 md:p-10`}>
        {me === undefined ? (
          <p className="text-on-surface-variant">로그인 상태를 확인하고 있어요</p>
        ) : (
          <>
            <h2 className="text-lg font-semibold text-on-surface">TrackSync 시작하기</h2>
            {verified && (
              <p role="status" className="text-sm text-tertiary">이메일 인증을 마쳤어요. 로그인해 주세요</p>
            )}
            {errorMessage && (
              <p role="alert" className="rounded-lg bg-error-container px-4 py-3 text-sm text-on-error-container">
                {errorMessage}
              </p>
            )}
            <div role="tablist" className="flex gap-1 rounded-lg bg-surface-container p-1">
              {([
                { mode: "login", label: "로그인", icon: LogIn },
                { mode: "signup", label: "회원가입", icon: UserPlus },
              ] as const).map((item) => (
                <button
                  key={item.mode}
                  id={`email-${item.mode}-tab`}
                  type="button"
                  role="tab"
                  aria-selected={tab === item.mode}
                  aria-controls="email-auth-panel"
                  onClick={() => setTab(item.mode)}
                  className={`inline-flex items-center justify-center gap-2 flex-1 rounded-lg px-3 py-2 text-on-surface-variant hover:text-on-surface aria-selected:bg-primary-container aria-selected:font-semibold aria-selected:text-on-primary-container disabled:opacity-60 ${FOCUS}`}
                >
                  <item.icon aria-hidden="true" className={ICON} />
                  {item.label}
                </button>
              ))}
            </div>
            <a href={`${API_URL}/auth/google/login`} className={BUTTON_OUTLINE}>
              <Image src="/google-g.svg" alt="" width={20} height={20} />
              Google 계정으로 계속하기
            </a>
            <div className="flex items-center gap-3 text-xs text-on-surface-variant">
              <span aria-hidden="true" className="h-px flex-1 bg-outline-variant" />
              또는 이메일로
              <span aria-hidden="true" className="h-px flex-1 bg-outline-variant" />
            </div>
            <div id="email-auth-panel" role="tabpanel" aria-labelledby={`email-${tab}-tab`}>
              {tab === "login" ? <EmailLoginForm /> : <EmailSignupForm />}
            </div>
          </>
        )}
      </section>
    </main>
  );
}
