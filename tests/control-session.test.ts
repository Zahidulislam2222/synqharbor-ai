import { describe, expect, it } from "vitest";
import { ApiError, endsSession } from "@/lib/control-api";

describe("which failures end the signed-in view", () => {
  it("keeps the session after a wrong password or code in a step-up check", () => {
    expect(endsSession(new ApiError("invalid_credentials", 401), true)).toBe(false);
    expect(endsSession(new ApiError("invalid_code", 401), true)).toBe(false);
  });

  it("ends the session for an expired session or any unknown 401", () => {
    expect(endsSession(new ApiError("authentication_required", 401), true)).toBe(true);
    expect(endsSession(new ApiError("something_new", 401), true)).toBe(true);
    expect(endsSession(new ApiError("unavailable", 401), true)).toBe(true);
  });

  it("treats step-up codes as session loss when there is no live or pending session", () => {
    expect(endsSession(new ApiError("invalid_code", 401), false)).toBe(true);
  });

  it("ignores other statuses and non-API errors", () => {
    expect(endsSession(new ApiError("permission_denied", 403), true)).toBe(false);
    expect(endsSession(new ApiError("unavailable", 0), true)).toBe(false);
    expect(endsSession(new Error("boom"), true)).toBe(false);
  });
});
