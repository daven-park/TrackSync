"use client";

import { useId, useState, type SubmitEvent } from "react";
import { submitInquiry, type InquiryInput, type InquiryResult } from "@/lib/inquiry";
import { BUTTON_PRIMARY, CARD, FOCUS, INPUT } from "./ui";

const EMPTY_INPUT: InquiryInput = { name: "", email: "", kind: "studio", message: "" };
const FIELD_ERRORS = new Map([
  ["name", "이름을 1~50자로 적어 주세요"],
  ["email", "이메일 형식을 확인해 주세요"],
  ["message", "문의 내용을 1~2000자로 적어 주세요"],
]);

export function InquiryForm() {
  const id = useId();
  const [input, setInput] = useState<InquiryInput>(EMPTY_INPUT);
  const [sending, setSending] = useState(false);
  const [result, setResult] = useState<InquiryResult | null>(null);
  const invalidField = result?.kind === "invalid" ? result.field : null;
  const validationMessage = invalidField === null ? "" : FIELD_ERRORS.get(invalidField) ?? "입력값을 확인해 주세요";

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setResult(null);
    setSending(true);
    const next = await submitInquiry(input);
    setResult(next);
    setSending(false);
    if (next.kind === "ok") setInput(EMPTY_INPUT);
  }

  return (
    <section id="contact" aria-label="문의하기" className={`${CARD} mx-auto flex w-full max-w-2xl flex-col gap-4 p-6`}>
      <h2 className="text-2xl font-bold text-on-surface">문의하기</h2>
      <p className="text-sm text-on-surface-variant">Studio·엔터프라이즈 구성이나 궁금한 점을 남겨 주세요.</p>
      <form aria-label="문의 보내기" onSubmit={submit} className="grid gap-4">
        <div className="grid gap-1">
          <label htmlFor={`${id}-name`}>이름</label>
          <input id={`${id}-name`} className={INPUT} required maxLength={50} value={input.name} onChange={(event) => setInput({ ...input, name: event.target.value })} />
          {invalidField === "name" && <p role="alert" className="text-sm text-error">{validationMessage}</p>}
        </div>
        <div className="grid gap-1">
          <label htmlFor={`${id}-email`}>이메일</label>
          <input id={`${id}-email`} type="email" className={INPUT} required value={input.email} onChange={(event) => setInput({ ...input, email: event.target.value })} />
          {invalidField === "email" && <p role="alert" className="text-sm text-error">{validationMessage}</p>}
        </div>
        <div className="grid gap-1">
          <label htmlFor={`${id}-kind`}>문의 종류</label>
          <select id={`${id}-kind`} value={input.kind} className={`h-9 rounded-lg border border-outline-variant bg-surface-container-lowest px-2 text-sm text-on-surface ${FOCUS}`}
            onChange={(event) => {
              const kind = event.target.value;
              if (kind === "studio" || kind === "enterprise" || kind === "other") setInput({ ...input, kind });
            }}>
            <option value="studio">Studio 플랜</option>
            <option value="enterprise">기업·엔터프라이즈</option>
            <option value="other">기타</option>
          </select>
        </div>
        <div className="grid gap-1">
          <label htmlFor={`${id}-message`}>문의 내용</label>
          <textarea id={`${id}-message`} className={INPUT.replace("h-10", "min-h-32 py-2")} required maxLength={2000} value={input.message} onChange={(event) => setInput({ ...input, message: event.target.value })} />
          {invalidField === "message" && <p role="alert" className="text-sm text-error">{validationMessage}</p>}
        </div>
        {invalidField !== null && !FIELD_ERRORS.has(invalidField) && <p role="alert" className="text-sm text-error">{validationMessage}</p>}
        <button type="submit" className={BUTTON_PRIMARY} disabled={sending}>문의 보내기</button>
        {result?.kind === "ok" && <p role="status" className="text-sm text-tertiary">문의를 보냈어요. 남겨 주신 이메일로 답할게요</p>}
        {result?.kind === "failed" && <p role="alert" className="text-sm text-error">문의를 보내지 못했어요. 잠시 뒤 다시 시도해 주세요</p>}
      </form>
    </section>
  );
}
