export default function PrivacyPage() {
  return (
    <main className="mx-auto max-w-3xl p-4 md:p-8 break-keep">
      <p className="rounded-full border border-warning px-3 py-1 text-xs font-semibold text-warning w-fit">법률 검토 전 초안</p>
      <h1 className="mt-4 text-3xl font-bold text-on-surface">개인정보처리방침(초안)</h1>
      <p className="mt-2 text-sm text-on-surface-variant">2026년 12월 5일</p>
      <section className="mt-6">
        <h2 className="text-lg font-semibold text-on-surface">1. 모으는 정보</h2>
        <ul className="mt-2 list-disc space-y-2 pl-5 text-on-surface-variant">
          <li>이메일 주소</li>
          <li>이메일 가입 시 비밀번호의 해시(원문은 저장하지 않음)</li>
          <li>Google 로그인 시 Google 계정 식별자</li>
          <li>분석한 영상의 제목·채널 이름·썸네일 주소·길이</li>
          <li>트랙·감지 구간·1초 단위 음량</li>
          <li>알림 기록</li>
          <li>문의할 때 남긴 이름·이메일·내용</li>
        </ul>
      </section>
      <section className="mt-6">
        <h2 className="text-lg font-semibold text-on-surface">2. 쓰는 목적</h2>
        <p className="mt-2 leading-7 text-on-surface-variant">로그인, 분석 결과 제공, 인증·비밀번호 재설정 메일, 문의 답변에만 씁니다.</p>
      </section>
      <section className="mt-6">
        <h2 className="text-lg font-semibold text-on-surface">3. 보관과 삭제</h2>
        <p className="mt-2 leading-7 text-on-surface-variant">올린 영상·오디오는 분석이 끝나면 지웁니다. 계정 정보와 분석 결과는 계정이 있는 동안 보관합니다(계정 삭제 기능은 준비 중이며, 그 전에는 문의로 삭제를 요청할 수 있습니다).</p>
      </section>
      <section className="mt-6">
        <h2 className="text-lg font-semibold text-on-surface">4. 제3자 제공</h2>
        <p className="mt-2 leading-7 text-on-surface-variant">법령에 따른 경우를 빼고 제3자에게 제공하지 않습니다. 메일 발송을 위해 운영자가 설정한 메일 서버를 거칩니다.</p>
      </section>
      <section className="mt-6">
        <h2 className="text-lg font-semibold text-on-surface">5. 문의</h2>
        <p className="mt-2 leading-7 text-on-surface-variant">요금제 페이지의 문의하기로 연락합니다.</p>
      </section>
    </main>
  );
}
