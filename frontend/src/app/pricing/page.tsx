import type { Metadata } from "next";
import { PricingPlans } from "@/components/pricing-plans";
import { PricingComparison } from "@/components/pricing-comparison";
import { PricingFaq } from "@/components/pricing-faq";
import { InquiryForm } from "@/components/inquiry-form";

export const metadata: Metadata = { title: "요금제 & 멤버십 · TrackSync" };
export default function PricingPage() {
  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-12 p-4 break-keep md:p-8">
      <header className="flex flex-col items-center gap-3 text-center">
        <p className="rounded-full border border-outline-variant px-3 py-1 text-xs font-semibold text-on-surface-variant">요금제 & 멤버십</p>
        <h1 className="text-3xl font-bold tracking-tight text-on-surface md:text-5xl">라이브 노래방송을 위한{" "}<br /><span className="text-secondary">TrackSync 요금제</span></h1>
        <p className="max-w-2xl text-on-surface-variant">지금은 모든 기능을 무료로 쓸 수 있어요. Creator Pro와 Studio는 출시를 준비하고 있어요.</p>
      </header>
      <PricingPlans /> <PricingComparison /> <PricingFaq /> <InquiryForm />
    </main>
  );
}
