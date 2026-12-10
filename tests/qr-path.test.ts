import { describe, expect, it } from "vitest";
import { QR_QUIET_ZONE, qrPath } from "@/lib/qr-path";

describe("two-step setup QR drawing", () => {
  it("draws one square per dark module, offset by the quiet zone", () => {
    const { size, path } = qrPath(["10", "01"]);
    expect(size).toBe(2 + QR_QUIET_ZONE * 2);
    expect(path).toBe("M4 4h1v1h-1zM5 5h1v1h-1z");
  });

  it("ignores anything that is not a dark module, so server data cannot inject markup", () => {
    expect(qrPath(["0<", "\"0"]).path).toBe("");
  });
});
