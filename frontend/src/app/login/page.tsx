"use client";

import { useEffect, useState } from "react";

const API_URL = process.env.NEXT_PUBLIC_SETLISTER_API_URL ?? "http://localhost:8000";

type Me = {
  id: number;
  email: string;
};

export default function LoginPage() {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API_URL}/auth/me`, { credentials: "include" })
      .then((res) => (res.ok ? (res.json() as Promise<Me>) : null))
      .then(setMe)
      .finally(() => setLoading(false));
  }, []);

  async function logout() {
    await fetch(`${API_URL}/auth/logout`, { method: "POST", credentials: "include" });
    setMe(null);
  }

  return (
    <main className="mx-auto max-w-md p-8">
      <h1 className="mb-6 text-2xl font-semibold">계정</h1>
      {loading ? (
        <p>확인 중...</p>
      ) : me ? (
        <div>
          <p className="mb-4">{me.email}로 로그인됨</p>
          <button onClick={logout} className="rounded border px-4 py-2">
            로그아웃
          </button>
        </div>
      ) : (
        <a href={`${API_URL}/auth/google/login`} className="inline-block rounded border px-4 py-2">
          Google로 로그인
        </a>
      )}
    </main>
  );
}
