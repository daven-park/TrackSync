// Shared by the API-response type guards (CONTRIBUTING.md 3.1: no unchecked `as` on API responses).
export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}
