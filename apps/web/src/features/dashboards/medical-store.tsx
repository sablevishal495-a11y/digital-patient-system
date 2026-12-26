"use client";

import { useTranslations } from "next-intl";

import { Empty } from "@/components/ui/states";

import { DashboardQuery } from "./dashboard-query";

export function MedicalStoreDashboard() {
  const t = useTranslations("dashboards.medical_store");
  return (
    <DashboardQuery
      name="medical_store"
      load={(api) => api.GET("/api/v1/dashboards/medical-store")}
    >
      {() => <Empty title={t("emptyTitle")}>{t("emptyText")}</Empty>}
    </DashboardQuery>
  );
}
