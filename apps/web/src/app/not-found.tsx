import { getTranslations } from "next-intl/server";

import { Folder } from "@/components/ui/folder";

export default async function NotFound() {
  const t = await getTranslations("notFound");
  return (
    <Folder tab={t("tab")} colour="plain" title={t("title")}>
      {/* A normal link: it loads a fresh page. */}
      {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
      <a href="/" className="text-brand font-semibold underline underline-offset-4">
        {t("goHome")}
      </a>
    </Folder>
  );
}
