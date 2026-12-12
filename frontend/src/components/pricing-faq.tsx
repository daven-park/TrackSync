import { CreditCard, Gift, Trash2 } from "lucide-react";
import { CARD, FOCUS } from "./ui";

const FAQS = [
  [
    "긴 방송(4시간 이상)도 분석되나요?",
    "네. YouTube 링크나 500MB 이하 파일이면 길이와 상관없이 10분 단위로 나눠 분석하고 하나의 타임라인으로 합쳐요. 걸리는 시간은 방송 길이에 따라 달라져요."
  ],
  [
    "토크나 잡담이 길게 섞여 있어도 곡을 찾나요?",
    "구간 분류 모델이 노래·허밍·대화·BGM 구간을 나눠 노래 구간만 트랙 후보로 만들어요. 곡명은 결과 화면에서 확인하고 채우면 돼요."
  ],
  [
    "결제는 언제부터 하나요?",
    "아직 결제를 받지 않아요. Creator Pro는 튜닝한 곡 인식 모델이 준비되면 출시하고, 그 전까지 지금의 모든 기능은 무료예요."
  ],
  [
    "올린 영상의 원본 오디오를 보관하나요?",
    "아니요. 분석이 끝나면 원본 오디오를 지우고, 결과 화면 파형을 그리기 위한 1초 단위 음량 숫자만 남겨요."
  ]
];

const TRUST_NOTES = [
  { Icon: Trash2, title: "원본 오디오는 분석 뒤 삭제", description: "타임라인과 1초 단위 음량만 남기고 오디오 파일은 지워요." },
  { Icon: CreditCard, title: "결제 정보를 받지 않아요", description: "Pro 출시 전에는 카드 정보를 입력할 곳이 없어요." },
  { Icon: Gift, title: "출시 전까지 모든 기능 무료", description: "지금 있는 기능은 모두 Free 플랜에서 쓸 수 있어요." },
];

export function PricingFaq() {
  return (
    <section aria-label="자주 묻는 질문" className="flex flex-col gap-4">
      <h2 className="text-2xl font-bold text-on-surface">자주 묻는 질문</h2>
      <div className="flex flex-col gap-3">
        {FAQS.map(([question, answer]) => (
          <details key={question} className={`${CARD} p-4`}>
            <summary className={`cursor-pointer font-semibold text-on-surface ${FOCUS} rounded-sm`}>{question}</summary>
            <p className="mt-3 text-sm text-on-surface-variant">{answer}</p>
          </details>
        ))}
      </div>
      <div className="grid gap-4 md:grid-cols-3">
        {TRUST_NOTES.map(({ Icon, title, description }) => (
          <article key={title} className={`${CARD} p-5`}>
            <Icon aria-hidden="true" className="size-5 text-secondary" />
            <h3 className="font-semibold">{title}</h3>
            <p className="text-sm text-on-surface-variant">{description}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
