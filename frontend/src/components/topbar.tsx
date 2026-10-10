"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { API_URL, fetchMe, type Me } from "@/lib/auth";

export function Topbar() {
  const router = useRouter();
  const [me, setMe] = useState<Me | null | undefined>(undefined); // undefined = still checking

  useEffect(() => {
    fetchMe().then(setMe);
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
    <header className="col-start-2 row-start-1 flex items-center justify-end gap-4 bg-surface-container-low px-3 pt-3 md:h-16 md:border-b md:border-outline-variant md:bg-transparent md:px-6 md:pt-0">
      {me && (
        <>
          <span className="hidden text-sm text-on-surface-variant md:inline">{me.email}</span>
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
