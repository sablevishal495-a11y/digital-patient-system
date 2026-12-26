import { cookies, headers } from "next/headers";
import { cache } from "react";

import type { components } from "./api-types";
import type { Me } from "./roles";

const API = process.env.API_INTERNAL_URL ?? "http://localhost:8000";
const SESSION_COOKIE = "__Host-dprs_session";

/** Who is logged in, asked fresh from the API for every page. Null when nobody is. */
export const getMe = cache(async (): Promise<Me | null> => {
  const session = (await cookies()).get(SESSION_COOKIE)?.value;
  if (!session) return null;
  const incoming = await headers();
  const response = await fetch(`${API}/api/v1/auth/me`, {
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
    headers: {
      Cookie: `${SESSION_COOKIE}=${session}`,
      "User-Agent": incoming.get("user-agent") ?? "",
      "X-Real-IP": incoming.get("x-real-ip") ?? "",
      // Opening a page is not proof that someone is sitting there.
      "X-Background-Refresh": "1",
    },
  });
  if (response.status === 401) return null;
  if (!response.ok) throw new Error("The API did not answer.");
  return (await response.json()) as Me;
});

/** The hospital's name for the login page. The page still opens if the API is down. */
export async function getHospitalName(): Promise<string | null> {
  try {
    const response = await fetch(`${API}/api/v1/public/config`, {
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });
    if (!response.ok) return null;
    return ((await response.json()) as components["schemas"]["PublicConfig"]).hospital_name;
  } catch {
    return null;
  }
}
