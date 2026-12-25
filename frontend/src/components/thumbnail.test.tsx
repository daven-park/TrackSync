import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { isHttpsUrl, Thumbnail } from "./thumbnail";

describe("Thumbnail", () => {
  it("renders an https url as a fixed-size img", () => {
    render(<Thumbnail url="https://i.ytimg.com/vi/abc/hqdefault.jpg" alt="영상 썸네일" width={64} height={36} />);
    const img = screen.getByRole("img", { name: "영상 썸네일" });
    expect(img).toHaveAttribute("src", "https://i.ytimg.com/vi/abc/hqdefault.jpg");
    expect(img).toHaveAttribute("width", "64");
    expect(img).toHaveAttribute("height", "36");
    expect(img).toHaveAttribute("loading", "lazy");
  });

  it("fills its box at 16:9 when fluid, for an image and a placeholder", () => {
    const { container, rerender } = render(
      <Thumbnail
        url="https://i.ytimg.com/vi/abc/hqdefault.jpg"
        alt="영상 썸네일"
        width={64}
        height={48}
        fluid
      />,
    );
    const img = screen.getByRole("img", { name: "영상 썸네일" });
    expect(img).not.toHaveAttribute("style");
    expect(img).toHaveAttribute("width", "64");
    expect(img).toHaveAttribute("height", "48");
    expect(img).toHaveAttribute("loading", "lazy");
    expect(img).toHaveAttribute("class", "aspect-video h-auto w-full rounded-md object-cover");

    rerender(<Thumbnail url={null} alt="영상 썸네일" width={64} height={48} fluid />);
    const placeholder = container.firstElementChild;
    expect(placeholder).toHaveAttribute("aria-hidden", "true");
    expect(placeholder).not.toHaveAttribute("style");
    expect(placeholder).toHaveAttribute("class", "aspect-video w-full rounded-md bg-surface-container-highest");
  });

  it("renders a placeholder box for a null url", () => {
    render(<Thumbnail url={null} alt="영상 썸네일" width={64} height={36} />);
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });

  it.each(["http://i.ytimg.com/vi/abc/hqdefault.jpg", "javascript:alert(1)", ""])(
    "renders a placeholder box for a non-https url (%s)",
    (url) => {
      render(<Thumbnail url={url} alt="영상 썸네일" width={64} height={36} />);
      expect(screen.queryByRole("img")).not.toBeInTheDocument();
    },
  );

  it("exposes isHttpsUrl as the trust boundary other components reuse", () => {
    expect(isHttpsUrl("https://example.com/x.jpg")).toBe(true);
    expect(isHttpsUrl("http://example.com/x.jpg")).toBe(false);
    expect(isHttpsUrl(null)).toBe(false);
  });
});
