import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { SubmitPanel } from "./submit-panel";

describe("SubmitPanel", () => {
  it("switches between link and file inputs", () => {
    render(<SubmitPanel />);

    expect(screen.getByRole("tab", { name: "YouTube 링크" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByLabelText("YouTube 링크")).toBeInTheDocument();
    expect(screen.queryByLabelText("파일을 여기에 끌어다 놓으세요")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "파일 업로드" }));

    expect(screen.getByRole("tab", { name: "파일 업로드" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByLabelText("파일을 여기에 끌어다 놓으세요")).toBeInTheDocument();
    expect(screen.queryByLabelText("YouTube 링크")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "YouTube 링크" }));

    expect(screen.getByLabelText("YouTube 링크")).toBeInTheDocument();
    expect(screen.queryByLabelText("파일을 여기에 끌어다 놓으세요")).not.toBeInTheDocument();
  });
});
