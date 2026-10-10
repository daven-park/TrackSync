"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

const API_URL = process.env.NEXT_PUBLIC_SETLISTER_API_URL ?? "http://localhost:8000";

type Me = {
  id: number;
  email: string;
};

// Narrows the /auth/me body (CONTRIBUTING.md 3.1: no unchecked `as` on API responses).
function isMe(body: unknown): body is Me {
  return (
    typeof body === "object" &&
    body !== null &&
    "id" in body &&
    typeof body.id === "number" &&
    "email" in body &&
    typeof body.email === "string"
  );
}

export function Topbar() {
  const router = useRouter();
  const [me, setMe] = useState<Me | null | undefined>(undefined); // undefined = still checking

  useEffect(() => {
    fetch(`${API_URL}/auth/me`, { credentials: "include" })
      .then((res) => (res.ok ? res.json() : null))
      .then((body: unknown) => setMe(isMe(body) ? body : null))
      .catch(() => setMe(null));
  }, []);

  async function logout() {
    try {
      await fetch(`${API_URL}/auth/logout`, { method: "POST", credentials: "include" });
    } catch {
      // The login page is the right place to land whether or not the request got through.
    }
    router.push("/login");
  }

  return (
    <header className="flex h-16 items-center justify-end gap-4 border-b border-outline-variant px-6">
      {me && (
        <>
          <span className="text-sm text-on-surface-variant">{me.email}</span>
          <button
            type="button"
            onClick={logout}
            className="rounded-lg border border-outline px-3 py-1.5 text-sm text-on-surface"
          >
            로그아웃
          </button>
        </>
      )}
      {me === null && (
        <Link
          href="/login"
          className="rounded-lg bg-primary px-3 py-1.5 text-sm font-semibold text-on-primary"
        >
          로그인
        </Link>
      )}
    </header>
  );
}
