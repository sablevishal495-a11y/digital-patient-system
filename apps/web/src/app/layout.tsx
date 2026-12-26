import "@fontsource/mukta/latin-400.css";
import "@fontsource/mukta/latin-600.css";
import "@fontsource/mukta/latin-700.css";
import "@fontsource/mukta/devanagari-400.css";
import "@fontsource/mukta/devanagari-600.css";
import "@fontsource/mukta/devanagari-700.css";
import "./globals.css";

import type { Metadata } from "next";
import { NextIntlClientProvider } from "next-intl";
import { getLocale, getTranslations } from "next-intl/server";
import type { ReactNode } from "react";

import { ConnectionBanner } from "@/components/connection-banner";
import { LanguageSwitch } from "@/components/language-switch";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("app");
  // One title for every page: a patient's name in a tab title would stay in browser history.
  return { title: t("name"), robots: { index: false, follow: false } };
}

export default async function RootLayout({ children }: { children: ReactNode }) {
  const t = await getTranslations("app");
  const isPilot = process.env.PILOT_MODE === "true";
  return (
    <html lang={await getLocale()}>
      <body>
        <NextIntlClientProvider>
          <a
            href="#main"
            className="bg-brand sr-only z-20 px-4 py-2 font-semibold text-white focus:not-sr-only focus:absolute"
          >
            {t("skip")}
          </a>
          <ConnectionBanner />
          {!isPilot && (
            <p
              data-testid="sample-banner"
              className="bg-tab-yellow px-4 py-1.5 text-center font-semibold"
            >
              {t("sampleOnly")}
            </p>
          )}
          <header className="border-line border-b bg-white">
            <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-6 px-4 py-2 sm:px-6">
              <p className="text-brand text-xl font-bold">{t("name")}</p>
              <LanguageSwitch />
            </div>
          </header>
          <main id="main" tabIndex={-1} className="mx-auto max-w-6xl px-4 py-6 sm:px-6 sm:py-8">
            {children}
          </main>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
