import { redirect } from "next/navigation";

import { homeFor } from "@/lib/roles";
import { getMe } from "@/lib/server-session";

export default async function Start() {
  const me = await getMe();
  redirect(me ? homeFor(me) : "/login");
}
