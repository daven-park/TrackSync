"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { API_URL } from "@/lib/auth";

type Mode = "youtube" | "file";

// Narrows the 202 body of POST /jobs/* (CONTRIBUTING.md 3.1: no unchecked `as` on API responses).
function isJobCreated(body: unknown): body is { jobId: number } {
  return typeof body === "object" && body !== null && "jobId" in body && typeof body.jobId === "number";
}

const TABS: { mode: Mode; label: string }[] = [
  { mode: "youtube", label: "YouTube 링크" },
  { mode: "file", label: "파일 업로드" },
];

type Failure = { message: string; signIn: boolean };

function failureFor(status: number, mode: Mode): Failure {
  if (status === 401) return { message: "로그인이 필요해요", signIn: true };
  if (status === 413) return { message: "500MB를 넘는 영상은 아직 처리할 수 없어요", signIn: false };
  if (status === 422 && mode === "youtube") {
    return { message: "영상 정보를 읽을 수 없어요. 링크를 확인해 주세요", signIn: false };
  }
  return { message: `요청을 처리하지 못했어요 (상태 코드 ${status})`, signIn: false };
}

export function SubmitPanel() {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("youtube");
  const [url, setUrl] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<Failure | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res = await fetch(`${API_URL}/jobs/youtube`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: url.trim() }),
        credentials: "include",
      });
      const body: unknown = res.ok ? await res.json() : null;
      if (isJobCreated(body)) {
        router.push(`/jobs/${body.jobId}`);
        return;
      }
      setError(failureFor(res.status, mode));
    } catch {
      setError({ message: "서버에 연결할 수 없어요", signIn: false });
    }
    setSubmitting(false);
  }

  return (
    <section className="flex flex-col gap-4 rounded-2xl border border-outline-variant bg-surface-container-low p-4 break-keep md:p-6">
      <div role="tablist" className="flex gap-2 rounded-lg bg-surface-container p-1">
        {TABS.map((tab) => (
          <button
            key={tab.mode}
            type="button"
            role="tab"
            aria-selected={mode === tab.mode}
            onClick={() => setMode(tab.mode)}
            className="flex-1 rounded-md px-3 py-2 text-on-surface-variant aria-selected:bg-primary aria-selected:text-on-primary"
          >
            {tab.label}
          </button>
        ))}
      </div>
      <form role="tabpanel" onSubmit={submit} className="flex flex-col gap-4">
        {mode === "youtube" ? (
          <>
            <input
              type="url"
              aria-label="YouTube 링크"
              placeholder="https://www.youtube.com/watch?v=…"
              value={url}
              onChange={(event) => {
                setUrl(event.target.value);
                setError(null);
              }}
              className="w-full rounded-lg border border-outline bg-surface-container-lowest px-3 py-2 text-on-surface"
            />
            <button
              type="submit"
              disabled={url.trim() === "" || submitting}
              className="rounded-lg bg-primary px-4 py-3 font-semibold text-on-primary disabled:opacity-50"
            >
              {submitting ? "제출 중…" : "분석 시작"}
            </button>
          </>
        ) : (
          <div
            role="group"
            aria-label="파일을 여기에 끌어다 놓으세요"
            className="flex min-h-32 items-center justify-center rounded-lg border border-dashed border-outline p-4 text-center text-on-surface-variant"
          >
            파일을 여기에 끌어다 놓으세요
          </div>
        )}
        {error && (
          <p role="alert" className="text-error">
            {error.message}
            {error.signIn && (
              <>
                {" "}
                <Link href="/login" className="font-semibold underline">
                  로그인하기
                </Link>
              </>
            )}
          </p>
        )}
      </form>
    </section>
  );
}
