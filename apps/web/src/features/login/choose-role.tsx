"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";

import { leaveTo, useSession } from "@/components/session";
import { Folder, TAB_BACKGROUND } from "@/components/ui/folder";
import { ErrorMessage } from "@/components/ui/states";
import { read } from "@/lib/api";
import { ROLE_COLOUR, ROLE_HOME, type Role } from "@/lib/roles";

export function ChooseRole() {
  const t = useTranslations();
  const { me, api } = useSession();
  const [error, setError] = useState<unknown>(null);
  const [chosen, setChosen] = useState<Role | null>(null);

  async function choose(role: Role) {
    if (chosen) return;
    setChosen(role);
    setError(null);
    try {
      await read(api.POST("/api/v1/auth/active-role", { body: { role } }));
      leaveTo(ROLE_HOME[role]);
    } catch (problem) {
      setError(problem);
      setChosen(null);
    }
  }

  return (
    <Folder tab={t("chooseRole.tab")} colour="plain" title={t("chooseRole.title")}>
      <p className="mb-5 max-w-prose">{t("chooseRole.why")}</p>
      {error !== null && <ErrorMessage error={error} />}
      <ul className="grid gap-3 sm:grid-cols-2">
        {me.roles.map((role) => (
          <li key={role}>
            <button
              type="button"
              aria-disabled={chosen !== null || undefined}
              onClick={() => choose(role)}
              className={`border-field w-full rounded-md border px-5 py-4 text-left text-lg font-semibold hover:brightness-95 aria-disabled:opacity-60 ${TAB_BACKGROUND[ROLE_COLOUR[role]]}`}
            >
              {t(`roles.${role}`)}
            </button>
          </li>
        ))}
      </ul>
    </Folder>
  );
}
