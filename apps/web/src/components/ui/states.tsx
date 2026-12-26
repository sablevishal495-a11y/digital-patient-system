"use client";

import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { ApiError } from "@/lib/api";

import { Button } from "./button";

export function Loading() {
  const t = useTranslations("states");
  return (
    <p role="status" className="text-soft py-6">
      {t("loading")}
    </p>
  );
}

/** Says what is missing and what to do next. */
export function Empty({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="border-line bg-desk/60 rounded-md border border-dashed p-6">
      <p className="text-lg font-semibold">{title}</p>
      <p className="text-soft mt-1 max-w-prose">{children}</p>
    </div>
  );
}

export function useErrorText(): (error: unknown) => string {
  const t = useTranslations("errors");
  return (error) => {
    const code = error instanceof ApiError ? error.code : "server_error";
    return t.has(code) ? t(code as "server_error") : t("server_error");
  };
}

export function ErrorMessage({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const t = useTranslations("states");
  const text = useErrorText();
  return (
    <div
      role="alert"
      className="border-danger bg-danger-pale rounded-md border-l-4 px-4 py-3 text-base"
    >
      <p className="font-semibold">{text(error)}</p>
      {error instanceof ApiError && error.requestId && (
        <p className="text-soft text-sm">{t("reference", { id: error.requestId.slice(0, 8) })}</p>
      )}
      {onRetry && (
        <Button look="secondary" className="mt-3" onClick={onRetry}>
          {t("tryAgain")}
        </Button>
      )}
    </div>
  );
}
