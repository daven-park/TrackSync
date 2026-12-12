import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { PLANS } from "@/lib/plans";
import { PricingPlans } from "./pricing-plans";
import { BUTTON_OUTLINE, BUTTON_PRIMARY, CARD } from "./ui";

it("shows monthly plan cards, their features and available actions", () => {
  render(<PricingPlans />);
  const section = screen.getByRole("region", { name: "요금제" });
  const cycle = within(section).getByRole("radiogroup", { name: "결제 주기" });
  expect(cycle).toHaveClass("self-center", "inline-flex", "gap-1", "rounded-lg", "bg-surface-container", "p-1");
  expect(within(cycle).getByRole("radio", { name: "월간" })).toBeChecked();
  expect(within(cycle).getByRole("radio", { name: "연간 (20% 할인)" })).not.toBeChecked();
  for (const radio of within(cycle).getAllByRole("radio")) {
    expect(radio.parentElement).toHaveClass("whitespace-nowrap", "px-4");
    expect(radio.parentElement).not.toHaveClass("px-3");
  }
  expect(section).toHaveClass("flex", "flex-col", "gap-6");
  const articles = within(section).getAllByRole("article");
  expect(articles.map((card) => card.getAttribute("aria-label"))).toEqual(PLANS.map((plan) => plan.name));
  expect(articles[0].parentElement).toHaveClass("grid", "gap-6", "lg:grid-cols-3");
  for (const plan of PLANS) {
    const card = within(section).getByRole("article", { name: plan.name });
    expect(card.firstElementChild).toHaveClass("flex", "min-h-6", "items-center", "justify-between");
    expect(card).toHaveClass("flex", "flex-col", "gap-4", "p-6");
    expect(within(card).getByRole("heading", { level: 3, name: plan.name })).toBeVisible();
    expect(within(card).getByText(plan.description)).toBeVisible();
    expect(within(card).getByText("/ 월")).toBeVisible();
    expect(card.lastElementChild).toHaveClass("mt-auto");
    const features = within(card).getAllByRole("listitem");
    expect(features).toHaveLength(plan.features.length);
    features.forEach((feature, index) => {
      expect(feature).toHaveTextContent(plan.features[index]);
      expect(feature.firstElementChild).toHaveClass("lucide-check", "mt-0.5", "size-4", "shrink-0", "text-secondary");
      expect(feature.firstElementChild).toHaveAttribute("aria-hidden", "true");
    });
  }
  const free = screen.getByRole("article", { name: "Free" });
  expect(free).toHaveClass(...CARD.split(" "));
  expect(within(free).getByText("₩0")).toBeVisible();
  expect(within(free).getAllByText("기본 플랜", { exact: true })).toHaveLength(1);
  expect(within(free).getAllByText("지금 쓰는 플랜", { exact: true })).toHaveLength(1);
  expect(free.firstElementChild).toHaveTextContent("기본 플랜");
  expect(free.lastElementChild).toHaveTextContent("지금 쓰는 플랜");
  expect(within(free).queryByRole("button")).not.toBeInTheDocument();
  const pro = screen.getByRole("article", { name: "Creator Pro" });
  expect(pro).toHaveClass("border-secondary", "ring-1", "ring-secondary");
  expect(pro).not.toHaveClass("border-outline-variant");
  expect(within(pro).getByText("추천")).toBeVisible();
  expect(within(pro).getByText("₩19,000")).toBeVisible();
  expect(within(pro).getByRole("button", { name: "출시 예정" })).toBeDisabled();
  expect(within(pro).getByRole("button", { name: "출시 예정" })).toHaveClass(...BUTTON_PRIMARY.split(" "), "w-full");
  const studio = screen.getByRole("article", { name: "Studio / Agency" });
  expect(within(studio).getByText("₩49,000")).toBeVisible();
  expect(within(studio).getByRole("link", { name: "문의하기" })).toHaveAttribute("href", "#contact");
  expect(within(studio).getByRole("link", { name: "문의하기" })).toHaveClass(...BUTTON_OUTLINE.split(" "), "w-full");
  expect(screen.queryByText(/^연 ₩/)).not.toBeInTheDocument();
});

it("switches to yearly monthly and total prices and back to monthly", () => {
  render(<PricingPlans />);
  const cycle = screen.getByRole("radiogroup", { name: "결제 주기" });
  const yearly = within(cycle).getByRole("radio", { name: "연간 (20% 할인)" });
  fireEvent.click(yearly);
  expect(yearly).toBeChecked();
  expect(within(cycle).getByRole("radio", { name: "월간" })).not.toBeChecked();
  const pro = screen.getByRole("article", { name: "Creator Pro" });
  const studio = screen.getByRole("article", { name: "Studio / Agency" });
  expect(within(pro).getByText("₩15,200")).toBeVisible();
  expect(within(pro).getByText("연 ₩182,400")).toBeVisible();
  expect(within(studio).getByText("₩39,200")).toBeVisible();
  expect(within(studio).getByText("연 ₩470,400")).toBeVisible();
  expect(within(screen.getByRole("article", { name: "Free" })).getByText("₩0")).toBeVisible();
  expect(screen.getAllByText(/^연 ₩/)).toHaveLength(2);
  fireEvent.click(within(cycle).getByRole("radio", { name: "월간" }));
  expect(within(pro).getByText("₩19,000")).toBeVisible();
  expect(screen.queryByText(/^연 ₩/)).not.toBeInTheDocument();
});
