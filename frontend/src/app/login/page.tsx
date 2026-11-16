"use client";

import Image from "next/image";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { Logo } from "@/components/logo";
import { API_URL, fetchMe, type Me } from "@/lib/auth";

// What the backend's `/login?error=<code>` redirects mean for the user (specs/031 contract); other codes show nothing.
const LOGIN_ERRORS = new Map([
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
  const error = useSearchParams().get("error");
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
    <main className="mx-auto grid w-full max-w-5xl gap-6 p-4 md:grid-cols-2 md:p-8">
      <section className="flex flex-col gap-6 rounded-2xl bg-surface-container-low p-6 md:p-10">
        <Logo />
        <h1 className="text-3xl leading-tight font-bold text-on-surface">
          노래방송 다시보기 타임스탬프, 직접 받아 적지 마세요
        </h1>
        <p className="text-on-surface-variant">
          영상 링크나 파일을 올리면 노래 구간을 찾고, 유튜브 댓글에 바로 붙여넣을 수 있는 타임스탬프 목록을 만들어요.
        </p>
      </section>
      <section className="flex flex-col justify-center gap-6 rounded-2xl border border-outline-variant bg-surface-container-lowest p-6 md:p-10">
        {me === undefined ? (
          <p className="text-on-surface-variant">로그인 상태를 확인하고 있어요</p>
        ) : (
          <>
            <h2 className="text-2xl font-semibold text-on-surface">TrackSync 시작하기</h2>
            {errorMessage && (
              <p role="alert" className="rounded-lg bg-error-container px-4 py-3 text-sm text-on-error-container">
                {errorMessage}
              </p>
            )}
            <a
              href={`${API_URL}/auth/google/login`}
              className="inline-flex items-center justify-center gap-3 rounded-lg border border-outline bg-surface px-4 py-3 font-semibold text-on-surface"
            >
              <Image src="/google-g.svg" alt="" width={20} height={20} />
              Google 계정으로 계속하기
            </a>
            <p className="text-sm text-on-surface-variant">
              Google 계정으로만 로그인할 수 있어요. 비밀번호는 저장하지 않아요.
            </p>
          </>
        )}
      </section>
    </main>
  );
}
