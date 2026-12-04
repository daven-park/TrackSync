"use client";

import { useState } from "react";
import { Check } from "lucide-react";
import { formatWon, PLANS, yearlyMonthly, yearlyTotal } from "@/lib/plans";
import { BUTTON_OUTLINE, BUTTON_PRIMARY, CARD, FOCUS } from "./ui";

export function PricingPlans() {
  const [yearly, setYearly] = useState(false);

  return (
    <section aria-label="요금제" className="flex flex-col gap-6">
      <div role="radiogroup" aria-label="결제 주기" className="self-center inline-flex gap-1 rounded-lg bg-surface-container p-1">
        {[{ label: "월간", yearly: false }, { label: "연간 (20% 할인)", yearly: true }].map((cycle) => (
          <label key={cycle.label} className={`inline-flex items-center justify-center gap-2 flex-1 rounded-lg whitespace-nowrap px-4 py-2 text-on-surface-variant hover:text-on-surface has-[:checked]:bg-primary-container has-[:checked]:font-semibold has-[:checked]:text-on-primary-container ${FOCUS.replaceAll("focus-visible:", "has-[:focus-visible]:")}`}>
            <input type="radio" name="billing-cycle" className="sr-only" checked={yearly === cycle.yearly} onChange={() => setYearly(cycle.yearly)} />
            {cycle.label}
          </label>
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        {PLANS.map((plan) => (
          <article key={plan.id} aria-label={plan.name} className={`${plan.id === "pro" ? `${CARD.replace("border-outline-variant", "border-secondary")} ring-1 ring-secondary` : CARD} flex flex-col gap-4 p-6`}>
            <div className="flex min-h-6 items-center justify-between">
              <p className="text-xs font-semibold tracking-wide text-on-surface-variant">{plan.tier}</p>
              {plan.status === "coming" && <span className="rounded-full border border-outline-variant px-2 py-0.5 text-xs font-semibold text-on-surface-variant">출시 예정</span>}
            </div>
            <h3 className="text-xl font-bold text-on-surface">{plan.name}</h3>
            <p className="text-sm text-on-surface-variant">{plan.description}</p>
            <p className="flex items-baseline gap-1">
              <span className="text-4xl font-bold tabular-nums text-on-surface">{formatWon(yearly ? yearlyMonthly(plan.price) : plan.price)}</span>
              <span className="text-sm text-on-surface-variant">/ 월</span>
            </p>
            {yearly && plan.price > 0 && <p className="text-sm text-on-surface-variant">연 {formatWon(yearlyTotal(plan.price))}</p>}
            <ul className="flex flex-col gap-2 text-sm">
              {plan.features.map((feature) => (
                <li key={feature} className="flex items-start gap-2">
                  <Check aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-secondary" />
                  <span>{feature}</span>
                </li>
              ))}
            </ul>
            <div className="mt-auto">
              {plan.id === "free" ? (
                <p className="rounded-lg border border-outline-variant px-4 py-2 text-center text-sm font-semibold text-on-surface-variant">지금 쓰는 플랜</p>
              ) : plan.id === "pro" ? (
                <button type="button" disabled className={`${BUTTON_PRIMARY} w-full`}>출시 예정</button>
              ) : (
                <a href="#contact" className={`${BUTTON_OUTLINE} w-full`}>문의하기</a>
              )}
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
