import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Copy } from "lucide-react";
import { CopyButton } from "./copy-button";
import { BUTTON_PRIMARY } from "./ui";

const TEXT = "00:14:32 윤하 - 사건의 지평선";

describe("CopyButton", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("shows a toast after copying and hides it after two seconds", async () => {
    vi.useFakeTimers();
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    const { unmount } = render(<CopyButton text={TEXT} label="전체 복사" className={BUTTON_PRIMARY} />);
    const button = screen.getByRole("button", { name: "전체 복사" });
    const copy = () => act(async () => fireEvent.click(button));
    const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    await copy();
    expect(writeText).toHaveBeenCalledWith(TEXT);
    const toast = screen.getByRole("status");
    expect(toast).toHaveTextContent("클립보드에 복사했어요");
    expect(toast.tagName).toBe("SPAN");
    expect(toast).toHaveClass("fixed", "bottom-6", "left-1/2", "z-50", "-translate-x-1/2", "inline-flex", "items-center", "gap-2", "rounded-full", "border", "border-outline-variant", "bg-surface-container-highest", "px-4", "py-2", "text-sm", "font-semibold", "text-on-surface", "shadow-lg");
    expect(toast.querySelector('svg[aria-hidden="true"]')).toHaveClass("size-4", "shrink-0", "text-tertiary");
    await advance(1999);
    expect(toast).toBeInTheDocument();
    await advance(1);
    expect(screen.queryByRole("status")).not.toBeInTheDocument();

    await copy();
    await advance(1500);
    await copy();
    await advance(1500);
    expect(screen.getByRole("status")).toBeInTheDocument();

    writeText.mockRejectedValueOnce(new DOMException("denied", "NotAllowedError"));
    await copy();
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("복사하지 못했어요. 텍스트를 직접 선택해 복사해 주세요");
    expect(alert).toHaveClass("text-error");
    expect(alert.previousElementSibling).toBe(button);
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    await advance(2000);
    expect(alert).toBeInTheDocument();
    await copy();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toBeInTheDocument();
    unmount();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("puts the given icon before the label", () => {
    const { rerender } = render(<CopyButton text={TEXT} label="전체 복사" className={BUTTON_PRIMARY} icon={Copy} />);
    const button = screen.getByRole("button", { name: "전체 복사" });
    const icon = button.querySelector('svg[aria-hidden="true"]');
    expect(icon).toHaveClass("size-4", "shrink-0");
    expect(button.firstElementChild).toBe(icon);
    expect(button).toHaveClass(...BUTTON_PRIMARY.split(" "));

    rerender(<CopyButton text="" label="전체 복사" className={BUTTON_PRIMARY} />);
    expect(button.querySelector("svg")).not.toBeInTheDocument();
    expect(button).toBeDisabled();
  });
});
