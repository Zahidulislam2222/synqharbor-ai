import { describe, expect, it } from "vitest";
import { pullRequestUrl, type Receipt } from "@/lib/control-api";

const receipt = (url: unknown): Receipt => ({
  id: "d", task_id: "t", content_hash: "h", destination: "github_pull_request",
  release: { status: "succeeded", error_code: null, receipt: { pull_request: { number: 1, url } }, review_status: null },
});

describe("pull request links on delivery receipts", () => {
  it("accepts only GitHub pull request URLs", () => {
    expect(pullRequestUrl(receipt("https://github.com/owner/repo/pull/12"))).toBe("https://github.com/owner/repo/pull/12");
    for (const bad of ["javascript:alert(1)", "https://github.com.evil.example/o/r/pull/1",
      "http://github.com/o/r/pull/1", "https://github.com/o/r/pull/1/../../x", 42, null]) {
      expect(pullRequestUrl(receipt(bad))).toBeUndefined();
    }
    expect(pullRequestUrl({ ...receipt(""), release: null })).toBeUndefined();
  });
});
