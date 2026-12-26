import { afterEach, expect, it, vi } from "vitest";

import { ApiError, createApi, read } from "@/lib/api";

function answer(status: number, body: unknown) {
  return vi.fn<(request: Request) => Promise<Response>>(async () =>
    Response.json(body, { status }),
  );
}
const failure = (code: string) => ({ error: { code, message: "x", request_id: "r1" } });
// openapi-fetch builds a Request, which needs a full address outside a browser.
const RealRequest = globalThis.Request;

function useFetch(fake: (request: Request) => Promise<Response>) {
  vi.stubGlobal("fetch", fake);
  vi.stubGlobal(
    "Request",
    class extends RealRequest {
      constructor(input: string | URL | Request, init?: RequestInit) {
        super(typeof input === "string" ? new URL(input, "http://localhost") : input, init);
      }
    },
  );
}
afterEach(() => vi.unstubAllGlobals());

it("sends the CSRF token and returns the data", async () => {
  const fetch = answer(200, { departments: [] });
  useFetch(fetch);
  const api = createApi({ csrfToken: "token" });
  expect(await read(api.GET("/api/v1/dashboards/ward-boy"))).toEqual({ departments: [] });
  expect(fetch.mock.calls[0]?.[0].headers.get("X-CSRF-Token")).toBe("token");
});

it.each([
  ["session_locked", 423, "onLocked"],
  ["not_signed_in", 401, "onSignedOut"],
] as const)("reports %s to the page", async (code, status, hook) => {
  useFetch(answer(status, failure(code)));
  const hooks = { onLocked: vi.fn(), onSignedOut: vi.fn() };
  await expect(read(createApi(hooks).GET("/api/v1/auth/me"))).rejects.toMatchObject({
    code,
    requestId: "r1",
  });
  for (const [name, called] of Object.entries(hooks)) {
    expect(called).toHaveBeenCalledTimes(name === hook ? 1 : 0);
  }
});

it("does not treat a wrong password as being logged out", async () => {
  useFetch(answer(401, failure("invalid_credentials")));
  const onSignedOut = vi.fn();
  await expect(read(createApi({ onSignedOut }).POST("/api/v1/auth/logout"))).rejects.toThrow();
  expect(onSignedOut).not.toHaveBeenCalled();
});

it("says that the network failed when no answer arrives", async () => {
  useFetch(async () => {
    throw new TypeError("Failed to fetch");
  });
  const problem = await read(createApi().GET("/api/v1/auth/me")).catch((e: unknown) => e);
  expect(problem).toBeInstanceOf(ApiError);
  expect(problem).toMatchObject({ code: "network" });
});

it("survives an answer that is not JSON", async () => {
  useFetch(async () => new Response("<html>Bad gateway</html>", { status: 502 }));
  await expect(read(createApi().GET("/api/v1/auth/me"))).rejects.toMatchObject({
    code: "server_error",
  });
});
