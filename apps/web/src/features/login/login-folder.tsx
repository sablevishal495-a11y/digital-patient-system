"use client";

import { useTranslations } from "next-intl";
import { Tabs } from "radix-ui";

import { PatientLogin } from "./patient-login";
import { StaffLogin } from "./staff-login";

const TAB = "folder-tab min-h-11 data-[state=inactive]:text-soft data-[state=inactive]:bg-white/70";

export function LoginFolder({ startWith }: { startWith: "staff" | "patient" }) {
  const t = useTranslations("login");
  return (
    <Tabs.Root defaultValue={startWith}>
      <Tabs.List aria-label={t("who")} className="flex">
        <Tabs.Trigger value="staff" className={`${TAB} data-[state=active]:bg-tab-green`}>
          {t("staff")}
        </Tabs.Trigger>
        <Tabs.Trigger value="patient" className={`${TAB} data-[state=active]:bg-tab-pink`}>
          {t("patient")}
        </Tabs.Trigger>
      </Tabs.List>
      <div className="border-line rounded-md rounded-tl-none border bg-white p-5 sm:p-7">
        <Tabs.Content value="staff">
          <StaffLogin />
        </Tabs.Content>
        <Tabs.Content value="patient">
          <PatientLogin />
        </Tabs.Content>
      </div>
    </Tabs.Root>
  );
}
