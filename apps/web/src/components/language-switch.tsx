"use client";

import { useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { useTransition } from "react";

import { LANGUAGE_COOKIE, LANGUAGE_NAMES, LANGUAGES, type Language } from "@/i18n/config";

function rememberLanguage(language: Language) {
  document.cookie = `${LANGUAGE_COOKIE}=${language}; path=/; max-age=31536000; samesite=lax; secure`;
}

export function LanguageSwitch() {
  const t = useTranslations("app");
  const current = useLocale();
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  function choose(language: Language) {
    rememberLanguage(language);
    startTransition(() => router.refresh());
  }

  return (
    <div role="group" aria-label={t("language")} aria-busy={pending} className="flex">
      {LANGUAGES.map((language) => (
        <button
          key={language}
          type="button"
          lang={language}
          aria-pressed={language === current}
          onClick={() => choose(language)}
          className="aria-pressed:text-ink text-brand min-h-11 px-2.5 underline-offset-4 hover:underline aria-pressed:font-bold aria-pressed:underline aria-pressed:decoration-2"
        >
          {LANGUAGE_NAMES[language]}
        </button>
      ))}
    </div>
  );
}
