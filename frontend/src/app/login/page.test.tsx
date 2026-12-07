import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const replace = vi.hoisted(() => vi.fn());
const search = vi.hoisted(() => ({ query: "" })); // the page's query string, set per test
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace }),
  useSearchParams: () => new URLSearchParams(search.query),
}));

vi.mock("@/components/email-login-form", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/components/email-login-form")>();
  return { EmailLoginForm: () => <><actual.EmailLoginForm /><span>이메일 로그인 폼</span></> };
});
vi.mock("@/components/email-signup-form", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/components/email-signup-form")>();
  return { EmailSignupForm: () => <><actual.EmailSignupForm /><span>이메일 회원가입 폼</span></> };
});

import { BUTTON_OUTLINE, CARD } from "@/components/ui";
import LoginPage from "./page";

const SIGNED_OUT = { ok: false, status: 401 };
const SIGNED_IN = { ok: true, json: async () => ({ id: 1, email: "user@example.com" }) };

describe("LoginPage", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    replace.mockClear();
    search.query = "";
  });

  it("shows the intro panel and Google sign-in link when signed out", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(SIGNED_OUT));

    render(<LoginPage />);
    await screen.findByRole("link", { name: "Google 계정으로 계속하기" });

    expect(screen.getByAltText("TrackSync")).toHaveClass("ring-outline");
    expect(
      screen.getByRole("heading", {
        level: 1,
        name: "노래방송 다시보기 타임스탬프, 직접 받아 적지 마세요",
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "영상 링크나 파일을 올리면 노래 구간을 찾고, 유튜브 댓글에 바로 붙여넣을 수 있는 타임스탬프 목록을 만들어요.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "TrackSync 시작하기" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Google 계정으로 계속하기" })).toHaveAttribute(
      "href",
      "http://localhost:8000/auth/google/login",
    );
  });

  it("restyles the panels and gives the Google link the outline button classes", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(SIGNED_OUT));

    const { container } = render(<LoginPage />);
    const google = await screen.findByRole("link", { name: "Google 계정으로 계속하기" });

    expect(screen.getByRole("main")).toHaveClass("break-keep");
    expect(google).toHaveClass(...BUTTON_OUTLINE.split(" "));
    expect(screen.getByRole("heading", { level: 1 }).parentElement).toHaveClass("rounded-xl", "bg-surface-container-low");
    expect(screen.getByRole("heading", { name: "TrackSync 시작하기" }).parentElement).toHaveClass(...CARD.split(" "));
    const accent = container.querySelector('[aria-hidden="true"].bg-primary-container');
    expect(accent).toHaveClass("h-1", "w-12", "rounded-full");
  });

  it("redirects signed-in users home", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(SIGNED_IN));

    render(<LoginPage />);

    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith("/");
      expect(screen.queryByRole("link", { name: "Google 계정으로 계속하기" })).not.toBeInTheDocument();
    });
  });

  it("shows a checking message before the auth check resolves", () => {
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(new Promise(() => {}))); // never resolves

    render(<LoginPage />);

    expect(screen.getByText("로그인 상태를 확인하고 있어요")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Google 계정으로 계속하기" })).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1 })).toBeInTheDocument();
  });

  it("keeps the email form inside the tab panel", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(SIGNED_OUT));
    render(<LoginPage />);
    expect(await screen.findByRole("tabpanel")).toHaveTextContent("이메일 로그인 폼");
  });

  it("has no account heading or logout button when signed out or signed in", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(SIGNED_OUT));
    const signedOut = render(<LoginPage />);
    await screen.findByRole("link", { name: "Google 계정으로 계속하기" });

    expect(screen.queryByRole("heading", { name: "계정" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "로그아웃" })).not.toBeInTheDocument();
    signedOut.unmount();

    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(SIGNED_IN));
    const signedIn = render(<LoginPage />);

    await waitFor(() => {
      expect(replace).toHaveBeenCalledWith("/");
      expect(signedIn.container).toBeEmptyDOMElement();
    });
    expect(screen.queryByText("로그아웃")).not.toBeInTheDocument();
  });

  it.each([
    ["a body of the wrong shape", vi.fn().mockResolvedValue({ ok: true, json: async () => ({ detail: "unexpected" }) })],
    ["a network error", vi.fn().mockRejectedValue(new TypeError("Failed to fetch"))],
  ])("shows the sign-in card and stays put when /auth/me answers with %s", async (_label, fetchMock) => {
    vi.stubGlobal("fetch", fetchMock);

    render(<LoginPage />);

    expect(await screen.findByRole("link", { name: "Google 계정으로 계속하기" })).toBeInTheDocument();
    expect(replace).not.toHaveBeenCalled();
  });

  it.each([
    ["not_configured", "이 서버에는 Google 로그인이 아직 설정되지 않았어요. README의 '로컬 Google 로그인' 순서대로 설정해 주세요."],
    ["denied", "로그인을 취소했어요. 다시 시도하려면 아래 버튼을 눌러 주세요."],
    ["failed", "로그인하지 못했어요. 잠시 후 다시 시도해 주세요."],
  ])("shows the message for the %s login error and keeps the Google link", async (code, message) => {
    search.query = `error=${code}`;
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(SIGNED_OUT));

    render(<LoginPage />);

    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    expect(screen.getByRole("link", { name: "Google 계정으로 계속하기" })).toBeInTheDocument();
  });

  it.each(["", "error=weird", "other=1"])("shows no message for the query %j", async (query) => {
    search.query = query;
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(SIGNED_OUT));

    render(<LoginPage />);
    await screen.findByRole("link", { name: "Google 계정으로 계속하기" });

    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

it("shows feature cards, tabs and the email divider", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(SIGNED_OUT));
  render(<LoginPage />);
  const login = await screen.findByRole("tab", { name: "로그인" });
  const signup = screen.getByRole("tab", { name: "회원가입" });
  expect(within(screen.getByRole("tablist")).getAllByRole("tab")).toHaveLength(2);
  expect(login).toHaveAttribute("aria-selected", "true");
  expect(screen.getByRole("tabpanel")).toHaveTextContent("이메일 로그인 폼");
  fireEvent.click(signup);
  expect(signup).toHaveAttribute("aria-selected", "true");
  expect(login).toHaveAttribute("aria-selected", "false");
  expect(screen.getByRole("tabpanel")).toHaveTextContent("이메일 회원가입 폼");
  fireEvent.click(login);
  expect(login).toHaveAttribute("aria-selected", "true");
  expect(screen.getByRole("tabpanel")).toHaveTextContent("이메일 로그인 폼");
  expect(screen.getByText("또는 이메일로")).toHaveClass("flex", "gap-3", "text-xs");
  const features = screen.getAllByRole("listitem");
  expect(features).toHaveLength(3);
  for (const [index, [title, description]] of [
    ["노래 구간 자동 감지", "토크·BGM과 나눠 노래 구간만 찾아요"],
    ["댓글 형식 4종", "유튜브 댓글에 바로 붙여넣어요"],
    ["공유 링크", "로그인 없이 볼 수 있게 보내요"],
  ].entries()) {
    expect(features[index]).toHaveClass(...CARD.split(" "), "p-4");
    expect(within(features[index]).getByText(title)).toHaveClass("text-sm", "font-semibold");
    expect(within(features[index]).getByText(description)).toHaveClass("text-xs", "text-on-surface-variant");
  }
  expect(screen.queryByText("Google 계정으로만 로그인할 수 있어요. 비밀번호는 저장하지 않아요.")).not.toBeInTheDocument();
});

it("shows the verified and invalid-token notices", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(SIGNED_OUT));
  for (const query of ["verified=1", "error=invalid_token", "verified=0"]) {
    search.query = query;
    const page = render(<LoginPage />);
    await screen.findByRole("link", { name: "Google 계정으로 계속하기" });
    if (query === "verified=1") {
      expect(screen.getByRole("status")).toHaveTextContent("이메일 인증을 마쳤어요. 로그인해 주세요");
      expect(screen.getByRole("status")).toHaveClass("text-sm", "text-tertiary");
    } else if (query === "error=invalid_token") {
      expect(screen.getByRole("alert")).toHaveTextContent("인증 링크가 만료됐거나 올바르지 않아요. 로그인 뒤 인증 메일을 다시 보내 주세요");
    } else {
      expect(screen.queryByRole("status")).not.toBeInTheDocument();
    }
    page.unmount();
  }
  search.query = "";
  vi.unstubAllGlobals();
});

});
