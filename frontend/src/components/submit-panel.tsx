"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { API_URL } from "@/lib/auth";

type Mode = "youtube" | "file";

const MAX_UPLOAD_BYTES = 500 * 1024 * 1024; // the backend's free tier limit (specs/001)

// Narrows the 202 body of POST /jobs/* (CONTRIBUTING.md 3.1: no unchecked `as` on API responses).
function isJobCreated(body: unknown): body is { jobId: number } {
  return typeof body === "object" && body !== null && "jobId" in body && typeof body.jobId === "number";
}

const TABS: { mode: Mode; label: string }[] = [
  { mode: "youtube", label: "YouTube 링크" },
  { mode: "file", label: "파일 업로드" },
];

type Failure = { message: string; signIn: boolean; offerFileUpload?: true };

function failureFor(status: number, mode: Mode): Failure {
  if (status === 401) return { message: "로그인이 필요해요", signIn: true };
  if (status === 413) return { message: "500MB를 넘는 영상은 아직 처리할 수 없어요", signIn: false };
  if (status === 422) {
    return mode === "youtube"
      ? { message: "영상 정보를 읽을 수 없어요. 링크를 확인해 주세요", signIn: false, offerFileUpload: true }
      : { message: "YouTube 재생 링크를 확인해 주세요", signIn: false };
  }
  return { message: `요청을 처리하지 못했어요 (상태 코드 ${status})`, signIn: false };
}

// What to send for the current input, or null while the form is not ready to submit.
function buildRequest(
  mode: Mode,
  url: string,
  file: File | null,
  playbackUrl: string,
): { path: string; init: RequestInit } | null {
  if (mode === "youtube") {
    const link = url.trim();
    if (link === "") return null;
    return {
      path: "youtube",
      init: { headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url: link }) },
    };
  }
  if (!file) return null;
  const form = new FormData();
  form.append("file", file);
  const link = playbackUrl.trim();
  if (link !== "") form.append("youtubeUrl", link);
  return { path: "video", init: { body: form } }; // the browser adds the multipart boundary header
}

export function SubmitPanel() {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("youtube");
  const [url, setUrl] = useState("");
  const [playbackUrl, setPlaybackUrl] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<Failure | null>(null);

  const request = buildRequest(mode, url, file, playbackUrl);

  // Shared by drop and the file chooser. Closing the chooser without a file leaves the selection alone.
  function choose(files: File[]) {
    if (files.length === 0) return;
    if (files.length > 1) {
      setFile(null);
      setError({ message: "파일은 한 번에 하나만 올릴 수 있어요", signIn: false });
      return;
    }
    if (files[0].size > MAX_UPLOAD_BYTES) {
      setFile(null);
      setError({ message: "500MB 이하 파일만 올릴 수 있어요", signIn: false });
      return;
    }
    setFile(files[0]);
    setError(null);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!request) return;
    setError(null);
    setSubmitting(true);
    try {
      const res = await fetch(`${API_URL}/jobs/${request.path}`, {
        method: "POST",
        credentials: "include",
        ...request.init,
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
            onClick={() => {
              setMode(tab.mode);
              setError(null);
            }}
            className="flex-1 rounded-md px-3 py-2 text-on-surface-variant aria-selected:bg-primary aria-selected:text-on-primary"
          >
            {tab.label}
          </button>
        ))}
      </div>
      <form role="tabpanel" onSubmit={submit} className="flex flex-col gap-4">
        {mode === "youtube" ? (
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
        ) : (
          <>
            <div
              role="group"
              aria-label="파일을 여기에 끌어다 놓으세요"
              onDragOver={(event) => event.preventDefault()} // allow dropping here
              onDrop={(event) => {
                event.preventDefault();
                choose(Array.from(event.dataTransfer.files));
              }}
              className="flex min-h-32 flex-col items-center justify-center gap-3 rounded-lg border border-dashed border-outline p-4 text-center text-on-surface-variant"
            >
              파일을 여기에 끌어다 놓으세요
              <label className="cursor-pointer rounded-lg border border-outline px-3 py-1.5 text-on-surface has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-primary">
                파일 선택
                <input
                  type="file"
                  accept="video/*,audio/*"
                  className="sr-only"
                  onChange={(event) => choose(Array.from(event.target.files ?? []))}
                />
              </label>
              {file && (
                <p className="text-on-surface">
                  {file.name} · {(file.size / (1024 * 1024)).toFixed(1)}MB
                </p>
              )}
              <p className="text-sm">최대 500MB · 영상 또는 오디오 파일</p>
            </div>
            <div className="flex flex-col gap-1.5 text-sm text-on-surface">
              <label htmlFor="playback-url">YouTube 재생 링크 (선택)</label>
              <input
                id="playback-url"
                type="url"
                placeholder="https://www.youtube.com/watch?v=…"
                aria-describedby="playback-url-hint"
                value={playbackUrl}
                onChange={(event) => {
                  setPlaybackUrl(event.target.value);
                  setError(null);
                }}
                className="w-full rounded-lg border border-outline bg-surface-container-lowest px-3 py-2 text-on-surface"
              />
              <span id="playback-url-hint" className="text-on-surface-variant">
                결과에서 영상을 재생하려면, 영상의 0:00부터 시간대가 같은 파일을 올려 주세요.
              </span>
            </div>
          </>
        )}
        <button
          type="submit"
          disabled={!request || submitting}
          className="rounded-lg bg-primary px-4 py-3 font-semibold text-on-primary disabled:opacity-50"
        >
          {submitting ? "제출 중…" : "분석 시작"}
        </button>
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
        {error?.offerFileUpload && (
          <button
            type="button"
            onClick={() => {
              setPlaybackUrl(url.trim());
              setMode("file");
              setError(null);
            }}
            className="self-start rounded-lg border border-outline px-3 py-2 text-sm font-semibold text-on-surface"
          >
            파일 업로드로 계속
          </button>
        )}
      </form>
    </section>
  );
}
