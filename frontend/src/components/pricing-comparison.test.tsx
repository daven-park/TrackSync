import { render, screen, within } from "@testing-library/react";
import { expect, it } from "vitest";
import { PricingComparison } from "./pricing-comparison";
import { CARD } from "./ui";

it("shows the contracted comparison headers and values in a scrollable table", () => {
  render(<PricingComparison />);
  const section = screen.getByRole("region", { name: "기능 비교" });
  expect(section).toHaveClass("flex", "flex-col", "gap-4");
  expect(within(section).getByRole("heading", { level: 2, name: "기능 비교" })).toHaveClass("text-2xl", "font-bold", "text-on-surface");
  const table = within(section).getByRole("table");
  expect(table).toHaveClass("min-w-[40rem]", "w-full", "text-sm");
  expect(table.parentElement).toHaveClass("overflow-x-auto", ...CARD.split(" "));
  const columns = within(table).getAllByRole("columnheader");
  expect(columns.map((column) => column.textContent)).toEqual(["기능", "Free", "Creator Pro", "Studio"]);
  for (const column of columns) expect(column).toHaveAttribute("scope", "col");

  const expected = [
    ["곡 인식 모델", "표준 모델", "튜닝한 상위 모델", "튜닝한 상위 모델"],
    ["분석할 수 있는 파일", "YouTube 링크 · 파일 500MB 이하", "출시 때 안내", "출시 때 안내"],
    ["댓글 형식·내보내기", "4종 · TXT/CSV", "4종 · TXT/CSV", "4종 · TXT/CSV"],
    ["공유 링크", "지원", "지원", "지원"],
    ["감지 구간·음량 파형", "지원", "지원", "지원"],
    ["실시간 스트림 모니터", "동시 1개 · 최대 8시간", "출시 때 안내", "출시 때 안내"],
  ];
  const rows = within(table).getAllByRole("row").slice(1);
  expect(rows).toHaveLength(expected.length);
  rows.forEach((row, index) => {
    const header = within(row).getByRole("rowheader");
    expect(header).toHaveTextContent(expected[index][0]);
    expect(header).toHaveAttribute("scope", "row");
    expect(within(row).getAllByRole("cell").map((cell) => cell.textContent)).toEqual(expected[index].slice(1));
  });
});
