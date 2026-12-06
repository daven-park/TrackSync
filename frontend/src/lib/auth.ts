export const API_URL = process.env.NEXT_PUBLIC_SETLISTER_API_URL ?? "http://localhost:8000";

export type Me = {
  id: number;
  email: string;
  emailVerified: boolean;
};

// Narrows the /auth/me body (CONTRIBUTING.md 3.1: no unchecked `as` on API responses).
function isMe(body: unknown): body is Omit<Me, "emailVerified"> & { emailVerified?: boolean } {
  return (
    typeof body === "object" &&
    body !== null &&
    "id" in body &&
    typeof body.id === "number" &&
    "email" in body &&
    typeof body.email === "string" &&
    (!("emailVerified" in body) || typeof body.emailVerified === "boolean")
  );
}

// The signed-in user, or null for anything else: 401, a network error, or a body of the wrong shape.
export async function fetchMe(): Promise<Me | null> {
  try {
    const res = await fetch(`${API_URL}/auth/me`, { credentials: "include" });
    const body: unknown = res.ok ? await res.json() : null;
    return isMe(body) ? { ...body, emailVerified: body.emailVerified ?? true } : null;
  } catch {
    return null;
  }
}
