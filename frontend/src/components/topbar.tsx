"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { API_URL, fetchMe, type Me } from "@/lib/auth";
import { BUTTON_OUTLINE_SM, BUTTON_PRIMARY_SM } from "./ui";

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
    <header className="col-start-2 row-start-1 flex items-center justify-end gap-4 bg-surface px-3 pt-3 md:h-16 md:border-b md:border-outline-variant md:px-6 md:pt-0">
      {me && (
        <>
          <span className="hidden text-sm text-on-surface-variant md:inline">{me.email}</span>
          <button type="button" onClick={logout} className={BUTTON_OUTLINE_SM}>
            로그아웃
          </button>
        </>
      )}
      {me === null && (
        <Link href="/login" className={BUTTON_PRIMARY_SM}>
          로그인
        </Link>
      )}
    </header>
  );
}
