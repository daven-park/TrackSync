"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useId, useState, type FormEvent } from "react";
import { AudioLines, AudioWaveform, ClipboardPaste, Link2, Lock, Upload, type LucideIcon } from "lucide-react";
import { API_URL } from "@/lib/auth";
import { isRecord } from "@/lib/guards";
import { RecentLives } from "./recent-lives";
import { BUTTON_OUTLINE, BUTTON_OUTLINE_SM, BUTTON_PRIMARY_LG, CARD, FOCUS, ICON, INPUT, LINK } from "./ui";

type Mode = "youtube" | "file";

const MAX_UPLOAD_BYTES = 500 * 1024 * 1024; // the backend's free tier limit (specs/001)

// Narrows the 202 body of POST /jobs/* (CONTRIBUTING.md 3.1: no unchecked `as` on API responses).
function isJobCreated(body: unknown): body is { jobId: number } {
  return typeof body === "object" && body !== null && "jobId" in body && typeof body.jobId === "number";
}

const TABS: { mode: Mode; label: string; icon: LucideIcon }[] = [
  { mode: "youtube", label: "YouTube 링크", icon: Link2 },
  { mode: "file", label: "파일 업로드", icon: Upload },
];

type Failure = { message: string; signIn: boolean; offerFileUpload?: true; playbackUrl?: string };

async function failureFor(response: Response, mode: Mode, url: string): Promise<Failure> {
  const { status } = response;
  if (status === 401) return { message: "로그인이 필요해요", signIn: true };
  if (status === 403) return { message: "이메일 인증을 마친 뒤 분석할 수 있어요", signIn: false };
  if (status === 413) return { message: "500MB를 넘는 영상은 아직 처리할 수 없어요", signIn: false };
  if (status === 422 && mode === "youtube") {
    let body: unknown;
    try {
      body = await response.json();
    } catch {
      body = null;
    }
    const detail = isRecord(body) && body.detail;
    const title = isRecord(detail) && detail.code === "audio_unavailable" && typeof detail.title === "string" && detail.title;
    if (title || detail === "could not read the YouTube video" || detail === "YouTube video lookup timed out") {
      return {
        message: title ? `‘${title}’의 오디오를 가져올 수 없어요` : "오디오를 가져올 수 없어요. 보유한 파일로 분석할 수 있어요",
        signIn: false, offerFileUpload: true, playbackUrl: url.trim(),
      };
    }
    return { message: "영상 정보를 읽을 수 없어요. 링크를 확인해 주세요", signIn: false, offerFileUpload: true };
  }
  return { message: `요청을 처리하지 못했어요 (상태 코드 ${status})`, signIn: false };
}

// What to send for the current input, or null while the form is not ready to submit.
function buildRequest(mode: Mode, url: string, file: File | null, playbackUrl?: string): { path: string; init: RequestInit } | null {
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
  if (playbackUrl) form.append("youtubeUrl", playbackUrl);
  return { path: "video", init: { body: form } }; // the browser adds the multipart boundary header
}

export function SubmitPanel() {
  const router = useRouter();
  const id = useId();
  const [mode, setMode] = useState<Mode>("youtube");
  const [url, setUrl] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<Failure | null>(null);

  const [playbackUrl, setPlaybackUrl] = useState<string>();
  const [linked, setLinked] = useState(false);
  const request = buildRequest(mode, url, file, linked ? playbackUrl : undefined);

  async function paste() {
    try {
      if (!navigator.clipboard?.readText) throw new Error("Clipboard reading is unavailable");
      const text = await navigator.clipboard.readText();
      setUrl(text);
      setError(null);
    } catch {
      setError({ message: "클립보드를 읽을 수 없어요. 직접 붙여넣어 주세요", signIn: false });
    }
  }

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

  async function sendRequest(pending: ReturnType<typeof buildRequest>, requestMode: Mode, submittedUrl = "") {
    if (!pending) return;
    setError(null);
    setSubmitting(true);
    try {
      const res = await fetch(`${API_URL}/jobs/${pending.path}`, {
        method: "POST",
        credentials: "include",
        ...pending.init,
      });
      const body: unknown = res.ok ? await res.json() : null;
      if (isJobCreated(body)) {
        router.push(`/jobs/${body.jobId}`);
        return;
      }
      setError(await failureFor(res, requestMode, submittedUrl));
    } catch {
      setError({ message: "서버에 연결할 수 없어요", signIn: false });
    }
    setSubmitting(false);
  }

  async function submitYoutube(url: string) {
    await sendRequest(buildRequest("youtube", url, null), "youtube", url);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (mode === "youtube") {
      await submitYoutube(url);
    } else {
      await sendRequest(request, mode);
    }
  }

  return (
    <section className={`flex flex-col gap-5 ${CARD} p-4 break-keep md:p-6`}>
      <div role="tablist" className="flex gap-1 rounded-lg bg-surface-container p-1">
        {TABS.map((tab) => (
          <button
            key={tab.mode}
            type="button"
            role="tab"
            aria-selected={mode === tab.mode}
            disabled={submitting}
            onClick={() => {
              setPlaybackUrl(undefined);
              setLinked(false);
              setMode(tab.mode);
              setError(null);
            }}
            className={`inline-flex items-center justify-center gap-2 flex-1 rounded-lg px-3 py-2 text-on-surface-variant hover:text-on-surface aria-selected:bg-primary-container aria-selected:font-semibold aria-selected:text-on-primary-container disabled:opacity-60 ${FOCUS}`}
          >
            <tab.icon aria-hidden="true" className={ICON} />
            {tab.label}
          </button>
        ))}
      </div>
      <form role="tabpanel" onSubmit={submit} className="flex flex-col gap-4">
        {mode === "youtube" ? (
          <>
            <label htmlFor={id} className="text-sm font-medium text-on-surface">YouTube 다시보기 링크</label>
            <div className="flex gap-2">
              <input
                id={id}
                type="url"
                disabled={submitting}
                placeholder="https://www.youtube.com/watch?v=…"
                value={url}
                onChange={(event) => {
                  setUrl(event.target.value);
                  setError(null);
                }}
                className={`${INPUT} min-w-0 flex-1`}
              />
              <button
                type="button"
                disabled={submitting}
                onClick={paste}
                className={`${BUTTON_OUTLINE} shrink-0`}
              >
                <ClipboardPaste aria-hidden="true" className={ICON} />
                붙여넣기
              </button>
            </div>
            <RecentLives disabled={submitting} onPick={(picked) => { setUrl(picked); void submitYoutube(picked); }} />
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <span className="text-on-surface-variant">다른 플랫폼</span>
              <span aria-disabled="true" className="inline-flex items-center gap-1.5 rounded-full border border-outline-variant px-3 py-1 text-on-surface-variant opacity-60">
                <Lock aria-hidden="true" className="size-3.5 shrink-0" />
                치지직·트위치 지원 예정
              </span>
            </div>
          </>
        ) : (
          <div
            role="group"
            aria-label="파일을 여기에 끌어다 놓으세요"
            onDragOver={(event) => event.preventDefault()} // allow dropping here
            onDrop={(event) => {
              event.preventDefault();
              choose(Array.from(event.dataTransfer.files));
            }}
            className="flex min-h-32 flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-outline bg-surface-container-low p-4 text-center text-on-surface-variant"
          >
            파일을 여기에 끌어다 놓으세요
            <p className="text-sm text-on-surface-variant">영상·오디오 파일 · 500MB 이하</p>
            <label className={`cursor-pointer has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-secondary ${BUTTON_OUTLINE_SM}`}>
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
          </div>
        )}
        {playbackUrl && (
          <div className="space-y-1 text-sm">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={linked} disabled={submitting}
                onChange={(event) => setLinked(event.target.checked)} />
              결과에 YouTube 다시보기 연결
            </label>
            <p className="break-all text-on-surface-variant">{playbackUrl}</p>
            <p className="text-on-surface-variant">파일과 영상이 같은 시점에 시작해야 트랙 시간이 맞아요.</p>
          </div>
        )}
        <div className="flex items-start gap-3 rounded-xl border border-outline-variant bg-surface-container-low p-4">
          <AudioWaveform aria-hidden="true" className="mt-0.5 size-5 shrink-0 text-secondary" />
          <div className="flex flex-col gap-0.5">
            <p className="text-sm font-semibold text-on-surface">가창 구간 자동 감지 · 기본 적용</p>
            <p className="text-sm text-on-surface-variant">토크·BGM 구간을 나눠 노래 구간만 트랙 후보로 만들어요</p>
          </div>
        </div>
        <button
          type="submit"
          disabled={!request || submitting}
          className={BUTTON_PRIMARY_LG}
        >
          <AudioLines aria-hidden="true" className="size-5 shrink-0" />
          {submitting ? "제출 중…" : "분석 시작"}
        </button>
        {error && (
          <p role="alert" className="text-sm text-error">
            {error.message}
            {error.signIn && (
              <>
                {" "}
                <Link href="/login" className={LINK}>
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
              setPlaybackUrl(error.playbackUrl);
              setMode("file");
              setError(null);
            }}
            className={`self-start ${BUTTON_OUTLINE_SM}`}
          >
            파일 업로드로 계속
          </button>
        )}
      </form>
    </section>
  );
}
