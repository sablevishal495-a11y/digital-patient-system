"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";
import { useState } from "react";

import { read } from "@/lib/api";
import { ROLE_COLOUR } from "@/lib/roles";

import { leaveTo, useSession } from "./session";
import { Button } from "./ui/button";
import { TAB_BACKGROUND } from "./ui/folder";
import { ErrorMessage } from "./ui/states";

/** Always shows who is logged in and in which role. */
export function AccountBar() {
  const t = useTranslations();
  const { me, api } = useSession();
  const [error, setError] = useState<unknown>(null);

  async function logOut() {
    try {
      await read(api.POST("/api/v1/auth/logout"));
      leaveTo("/login");
    } catch (problem) {
      setError(problem);
    }
  }

  return (
    <div className="mb-6 grid gap-3">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <p className="mr-auto">
          <span className="font-semibold">{me.display_name}</span>
          {me.active_role && (
            <span
              data-testid="active-role"
              className={`ml-3 inline-block rounded px-2 py-0.5 font-semibold ${TAB_BACKGROUND[ROLE_COLOUR[me.active_role]]}`}
            >
              {t(`roles.${me.active_role}`)}
            </span>
          )}
        </p>
        {me.roles.length > 1 && me.active_role && (
          <Link
            href="/choose-role"
            prefetch={false}
            className="text-brand inline-flex min-h-11 items-center font-semibold underline underline-offset-4"
          >
            {t("chooseRole.change")}
          </Link>
        )}
        <Button look="secondary" onClick={logOut}>
          {t("app.logOut")}
        </Button>
      </div>
      {error !== null && <ErrorMessage error={error} />}
    </div>
  );
}
