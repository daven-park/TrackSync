import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { ExportInput, ExportTrack } from "@/lib/export";
import { ExportButtons } from "./export-buttons";
import { BUTTON_OUTLINE_SM } from "./ui";

const INPUT: ExportInput = {
  tracks: [
    { kind: "song", startTime: 1690, endTime: null, title: "Hype Boy", artist: "NewJeans", note: null, confidence: null },
    { kind: "song", startTime: 872, endTime: 1094, title: "사건의 지평선", artist: "윤하", note: null, confidence: 0.93 },
  ],
  durationSeconds: 14400,
  sourceTitle: "a/b",
};

// Stands in for the browser's download: remembers the blob and the link that was clicked.
function stubDownload() {
  const blobs: Blob[] = [];
  const createObjectURL = vi.fn((blob: Blob) => {
    blobs.push(blob);
    return "blob:tracksync-test";
  });
  const revokeObjectURL = vi.fn();
  Object.assign(URL, { createObjectURL, revokeObjectURL }); // jsdom has neither
  const clicked: { href: string; download: string }[] = [];
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
    clicked.push({ href: this.href, download: this.download });
  });
  return { blobs, clicked, revokeObjectURL };
}

// A BOM survives here, where `blob.text()` would strip it.
async function bytesToText(blob: Blob) {
  return new TextDecoder("utf-8", { ignoreBOM: true }).decode(await blob.arrayBuffer());
}

describe("ExportButtons", () => {
  it("styles the download buttons as small outline buttons", () => {
    render(<ExportButtons input={INPUT} />);

    for (const name of ["TXT 받기", "CSV 받기"]) {
      expect(screen.getByRole("button", { name })).toHaveClass(...BUTTON_OUTLINE_SM.split(" "));
    }
  });

  it("puts download icons on the buttons in a contents wrapper", () => {
    render(<ExportButtons input={INPUT} />);

    for (const name of ["TXT 받기", "CSV 받기"]) {
      const button = screen.getByRole("button", { name });
      const icon = button.querySelector('svg[aria-hidden="true"]');
      expect(icon).toHaveClass("size-4", "shrink-0");
      expect(button.firstElementChild).toBe(icon);
      expect(button.parentElement).toHaveClass("contents");
    }
  });

  afterEach(() => {
    vi.restoreAllMocks();
    Reflect.deleteProperty(URL, "createObjectURL");
    Reflect.deleteProperty(URL, "revokeObjectURL");
  });

  it("downloads the comment as TXT", async () => {
    const { blobs, clicked, revokeObjectURL } = stubDownload();
    render(<ExportButtons input={INPUT} />);

    fireEvent.click(screen.getByRole("button", { name: "TXT 받기" }));

    expect(clicked).toEqual([{ href: "blob:tracksync-test", download: "a_b-tracklist.txt" }]);
    expect(blobs[0].type).toBe("text/plain;charset=utf-8");
    expect(await bytesToText(blobs[0])).toBe("00:14:32 윤하 - 사건의 지평선\n00:28:10 NewJeans - Hype Boy");
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:tracksync-test");
  });

  it("downloads the TXT in the chosen format", async () => {
    const { blobs, clicked, revokeObjectURL } = stubDownload();
    const { rerender } = render(<ExportButtons input={INPUT} format="bracket" />);

    fireEvent.click(screen.getByRole("button", { name: "TXT 받기" }));

    expect(clicked).toEqual([{ href: "blob:tracksync-test", download: "a_b-tracklist.txt" }]);
    expect(blobs[0].type).toBe("text/plain;charset=utf-8");
    expect(await bytesToText(blobs[0])).toBe("[00:14:32] 윤하 - 사건의 지평선\n[00:28:10] NewJeans - Hype Boy");
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:tracksync-test");

    rerender(<ExportButtons input={{ ...INPUT, tracks: [ { ...INPUT.tracks[0], title: null } ] }} format="bracket" />);
    expect(screen.getByRole("button", { name: "TXT 받기" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "CSV 받기" })).toBeEnabled();
  });

  it("downloads the suggested lines only when includeSuggestions is on", async () => {
    const { blobs } = stubDownload();
    const candidate: ExportTrack = {
      kind: "song", startTime: 1800, endTime: null, title: null, artist: null, note: null, confidence: null,
      suggestions: [{ title: "별빛", artist: "가수 A", score: 0.91, lowConfidence: false }],
    };
    const input = { ...INPUT, tracks: [...INPUT.tracks, candidate] };
    const { rerender } = render(<ExportButtons input={input} format="bracket" />);

    fireEvent.click(screen.getByRole("button", { name: "TXT 받기" }));
    expect(await bytesToText(blobs[0])).toBe("[00:14:32] 윤하 - 사건의 지평선\n[00:28:10] NewJeans - Hype Boy");

    rerender(<ExportButtons input={input} format="bracket" includeSuggestions />);
    fireEvent.click(screen.getByRole("button", { name: "TXT 받기" }));
    expect(await bytesToText(blobs[1])).toBe("[00:14:32] 윤하 - 사건의 지평선\n[00:28:10] NewJeans - Hype Boy\n[00:30:00] 가수 A - 별빛");

    rerender(<ExportButtons input={{ ...INPUT, tracks: [candidate] }} includeSuggestions />);
    expect(screen.getByRole("button", { name: "TXT 받기" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "TXT 받기" }));
    expect(await bytesToText(blobs[2])).toBe("00:30:00 가수 A - 별빛");

    rerender(<ExportButtons input={{ ...INPUT, tracks: [candidate] }} includeSuggestions={false} />);
    expect(screen.getByRole("button", { name: "TXT 받기" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "CSV 받기" })).toBeEnabled();
  });

  it("downloads the tracks as CSV", async () => {
    const { blobs, clicked, revokeObjectURL } = stubDownload();
    render(<ExportButtons input={INPUT} />);

    fireEvent.click(screen.getByRole("button", { name: "CSV 받기" }));

    expect(clicked).toEqual([{ href: "blob:tracksync-test", download: "a_b-tracklist.csv" }]);
    expect(blobs[0].type).toBe("text/csv;charset=utf-8");
    expect(await bytesToText(blobs[0])).toBe(
      "﻿start,end,artist,title,confidence\r\n00:14:32,00:18:14,윤하,사건의 지평선,0.93\r\n00:28:10,,NewJeans,Hype Boy,",
    );
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:tracksync-test");
  });

  it("disables export with nothing to export", () => {
    const candidate: ExportTrack = { kind: "song", startTime: 100, endTime: null, title: null, artist: null, note: null, confidence: null };
    const { rerender } = render(<ExportButtons input={INPUT} />);
    expect(screen.getByRole("button", { name: "TXT 받기" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "CSV 받기" })).toBeEnabled();

    // Only candidates: nothing for a comment, but the CSV can still be filled in later.
    rerender(<ExportButtons input={{ ...INPUT, tracks: [candidate] }} />);
    expect(screen.getByRole("button", { name: "TXT 받기" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "CSV 받기" })).toBeEnabled();

    rerender(<ExportButtons input={{ ...INPUT, tracks: [] }} />);
    expect(screen.getByRole("button", { name: "TXT 받기" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "CSV 받기" })).toBeDisabled();
  });
});
