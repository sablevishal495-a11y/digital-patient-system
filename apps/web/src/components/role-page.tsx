import { redirect } from "next/navigation";
import { getTranslations } from "next-intl/server";
import type { ReactNode } from "react";

import { getMe } from "@/lib/server-session";
import { homeFor, ROLE_COLOUR, type Role } from "@/lib/roles";

import { AccountBar } from "./account-bar";
import { SessionProvider } from "./session";
import { Folder } from "./ui/folder";

/**
 * Checks the role on the server before anything of the page is sent. The API checks again for
 * every piece of data, so this is a second lock and not the only one.
 */
export async function RolePage({ role, children }: { role: Role; children: ReactNode }) {
  const me = await getMe();
  if (!me) redirect("/login");
  if (!me.locked && !me.active_role) redirect("/choose-role");
  const allowed = me.active_role === role;

  return (
    <SessionProvider key={me.csrf_token} me={me}>
      <AccountBar />
      {me.locked ? null : allowed ? children : <NoPermission home={homeFor(me)} />}
    </SessionProvider>
  );
}

async function NoPermission({ home }: { home: string }) {
  const t = await getTranslations("noPermission");
  return (
    <Folder tab={t("tab")} colour="plain" title={t("title")}>
      <p className="mb-4 max-w-prose">{t("why")}</p>
      <a href={home} className="text-brand font-semibold underline underline-offset-4">
        {t("goHome")}
      </a>
    </Folder>
  );
}

/** The folder of one role's dashboard, in that role's colour. */
export function RoleFolder({
  role,
  title,
  children,
}: {
  role: Role;
  title: string;
  children: ReactNode;
}) {
  return (
    <Folder colour={ROLE_COLOUR[role]} title={title}>
      {children}
    </Folder>
  );
}
