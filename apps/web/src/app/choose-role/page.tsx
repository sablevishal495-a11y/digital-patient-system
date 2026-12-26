import { redirect } from "next/navigation";

import { AccountBar } from "@/components/account-bar";
import { SessionProvider } from "@/components/session";
import { ChooseRole } from "@/features/login/choose-role";
import { getMe } from "@/lib/server-session";
import { homeFor } from "@/lib/roles";

export default async function ChooseRolePage() {
  const me = await getMe();
  if (!me) redirect("/login");
  if (me.kind === "patient") redirect(homeFor(me));
  return (
    <SessionProvider key={me.csrf_token} me={me}>
      <AccountBar />
      {!me.locked && <ChooseRole />}
    </SessionProvider>
  );
}
