import type { JSX } from "react";
import { SlidersHorizontal } from "lucide-react";
import { CARD, FOCUS } from "./ui";

export function AnalysisModelCard(): JSX.Element {
  return (
    <section aria-label="분석 모델" className={`${CARD} flex flex-col gap-4 p-4 md:p-6`}>
      <h2 className="flex items-center gap-2 text-lg font-semibold text-on-surface">
        <SlidersHorizontal aria-hidden="true" className="size-5 shrink-0 text-secondary" />
        분석 모델
      </h2>
      <p className="text-sm text-on-surface-variant">요금제에 따라 곡 인식 모델이 달라져요.</p>
      <div role="radiogroup" aria-label="분석 모델 선택" className="flex flex-col gap-3">
        <label className="flex items-start gap-3 rounded-xl border p-4 border-secondary bg-primary-container/25">
          <input
            type="radio"
            name="analysis-model"
            value="standard"
            checked
            readOnly
            className={`mt-1 size-4 shrink-0 accent-secondary ${FOCUS}`}
          />
          <span className="flex min-w-0 flex-col gap-1">
            <span className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-on-surface">표준</span>
              <span className="rounded-full border border-outline-variant px-2 py-0.5 text-xs font-semibold text-on-surface-variant">
                기본 · 무료
              </span>
            </span>
            <span className="block text-sm text-on-surface-variant">
              TrackSync가 학습한 기본 모델로 노래 구간을 찾아요. 곡명은 결과 화면에서 확인하고 채워요.
            </span>
          </span>
        </label>
        <label className="flex items-start gap-3 rounded-xl border border-outline-variant p-4 opacity-60 cursor-not-allowed">
          <input
            type="radio"
            name="analysis-model"
            value="pro"
            disabled
            className={`mt-1 size-4 shrink-0 accent-secondary ${FOCUS}`}
          />
          <span className="flex min-w-0 flex-col gap-1">
            <span className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-on-surface">Pro</span>
              <span className="rounded-full border border-outline-variant px-2 py-0.5 text-xs font-semibold text-on-surface-variant">
                준비 중
              </span>
            </span>
            <span className="block text-sm text-on-surface-variant">더 정밀하게 튜닝한 곡 인식 모델로 분석해요.</span>
            <span className="flex flex-col gap-0.5">
              <span className="block text-sm text-on-surface-variant">
                <span aria-hidden="true">·</span> 튜닝한 상위 곡 인식 모델
              </span>
              <span className="block text-sm text-on-surface-variant">
                <span aria-hidden="true">·</span> 제공되는 모든 기능
              </span>
              <span className="block text-sm text-on-surface-variant">
                <span aria-hidden="true">·</span> 고도화 서비스 우선 제공
              </span>
            </span>
          </span>
        </label>
      </div>
    </section>
  );
}
