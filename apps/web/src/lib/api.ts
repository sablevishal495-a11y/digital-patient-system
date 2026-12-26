import createClient, { type Client } from "openapi-fetch";

import type { paths } from "./api-types";

/** An error that is safe to show. `code` matches an entry under "errors" in the language files. */
export class ApiError extends Error {
  constructor(
    readonly code: string,
    readonly requestId?: string,
  ) {
    super(code);
    this.name = "ApiError";
  }
}

export type Api = Client<paths>;

interface Hooks {
  csrfToken?: string;
  onRequest?: () => void;
  onLocked?: () => void;
  onSignedOut?: () => void;
}

function errorFrom(body: unknown): ApiError {
  const error = (body as { error?: { code?: string; request_id?: string } } | undefined)?.error;
  return new ApiError(error?.code ?? "server_error", error?.request_id);
}

export function createApi({ csrfToken, onRequest, onLocked, onSignedOut }: Hooks = {}): Api {
  const api = createClient<paths>({ baseUrl: "", credentials: "same-origin", cache: "no-store" });
  api.use({
    onRequest({ request }) {
      if (csrfToken) request.headers.set("X-CSRF-Token", csrfToken);
      onRequest?.();
      return request;
    },
    async onResponse({ response }) {
      if (response.ok) return;
      const error = errorFrom(await response.json().catch(() => undefined));
      if (error.code === "session_locked") onLocked?.();
      if (error.code === "not_signed_in") onSignedOut?.();
      throw error;
    },
    onError({ error }) {
      // The request never got an answer, so nobody can say that anything was saved.
      return error instanceof ApiError ? error : new ApiError("network");
    },
  });
  return api;
}

/** Returns the data of a successful call. Every failure is an ApiError. */
export async function read<T>(call: Promise<{ data?: T }>): Promise<T> {
  const { data } = await call;
  return data as T;
}
