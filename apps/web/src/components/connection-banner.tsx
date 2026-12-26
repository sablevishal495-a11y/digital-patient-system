"use client";

import { useTranslations } from "next-intl";
import { useSyncExternalStore } from "react";

function subscribe(onChange: () => void) {
  window.addEventListener("online", onChange);
  window.addEventListener("offline", onChange);
  return () => {
    window.removeEventListener("online", onChange);
    window.removeEventListener("offline", onChange);
  };
}

export function ConnectionBanner() {
  const t = useTranslations("app");
  const online = useSyncExternalStore(
    subscribe,
    () => navigator.onLine,
    () => true,
  );
  return (
    <div role="alert" className="sticky top-0 z-10">
      {!online && (
        <p className="bg-danger px-4 py-2 text-center font-semibold text-white">{t("offline")}</p>
      )}
    </div>
  );
}
