"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";

import { read } from "@/lib/api";

import { leaveTo, useSession } from "./session";
import { Button } from "./ui/button";
import { Field } from "./ui/field";
import { Folder } from "./ui/folder";
import { ErrorMessage } from "./ui/states";

/** Replaces the page completely. The hidden page is not waiting underneath. */
export function LockScreen({ onUnlocked }: { onUnlocked: () => void }) {
  const t = useTranslations("lock");
  const { me, api } = useSession();
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function unlock(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = event.currentTarget;
    const password = String(new FormData(form).get("password") ?? "");
    setBusy(true);
    setError(null);
    try {
      await read(api.POST("/api/v1/auth/unlock", { body: { password } }));
      onUnlocked();
    } catch (problem) {
      setError(problem);
      form.reset();
    } finally {
      setBusy(false);
    }
  }

  async function logOut() {
    try {
      await read(api.POST("/api/v1/auth/logout"));
      leaveTo("/login");
    } catch (problem) {
      setError(problem);
    }
  }

  return (
    <div className="mx-auto max-w-md">
      <Folder tab={t("tab")} colour="plain" title={me.display_name}>
        <p className="text-soft mb-5">{t("why")}</p>
        <form onSubmit={unlock} className="grid gap-4">
          {error !== null && <ErrorMessage error={error} />}
          <Field
            label={t("password")}
            name="password"
            type="password"
            autoComplete="current-password"
            required
            autoFocus
          />
          <Button type="submit" busy={busy}>
            {t("unlock")}
          </Button>
          <Button look="quiet" onClick={logOut}>
            {t("notYou")}
          </Button>
        </form>
      </Folder>
    </div>
  );
}
