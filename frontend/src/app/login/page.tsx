"use client";

import Image from "next/image";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Logo } from "@/components/logo";
import { API_URL, fetchMe, type Me } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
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
