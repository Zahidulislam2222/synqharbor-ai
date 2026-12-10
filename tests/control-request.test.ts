import { afterEach, describe, expect, it, vi } from "vitest";
import { request } from "@/lib/control-api";

/** The server checks X-CSRF-Token on every non-GET request; a body-less DELETE must carry it too. */
describe("control API requests carry the CSRF token", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  const sent = async (body: unknown, method?: string) => {
    const fetchMock = vi.fn(async () => new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);
    await request("/workspaces/w/files/f", "token-123", body, method);
    const init = (fetchMock.mock.calls[0] as unknown[])[1] as RequestInit;
    return { method: init.method, headers: init.headers as Record<string, string> };
  };

  it("sends the token on a body-less DELETE, without a JSON content type", async () => {
    const { method, headers } = await sent(undefined, "DELETE");
    expect(method).toBe("DELETE");
    expect(headers["X-CSRF-Token"]).toBe("token-123");
    expect(headers["Content-Type"]).toBeUndefined();
  });

  it("sends token and JSON type on writes with a body, and nothing on reads", async () => {
    const post = await sent({ a: 1 });
    expect(post.method).toBe("POST");
    expect(post.headers).toMatchObject({ "X-CSRF-Token": "token-123", "Content-Type": "application/json" });
    const get = await sent(undefined);
    expect(get.method).toBe("GET");
    expect(get.headers["X-CSRF-Token"]).toBeUndefined();
  });
});
