"use client";

import { useTranslations } from "next-intl";

import { Empty } from "@/components/ui/states";

import { DashboardQuery, Facts } from "./dashboard-query";

export function WardBoyDashboard() {
  const t = useTranslations("dashboards.ward_boy");
  return (
    <DashboardQuery name="ward_boy" load={(api) => api.GET("/api/v1/dashboards/ward-boy")}>
      {(data) => (
        <>
          <Facts items={[[t("departments"), data.departments.join(", ") || t("noDepartments")]]} />
          <Empty title={t("emptyTitle")}>{t("emptyText")}</Empty>
        </>
      )}
    </DashboardQuery>
  );
}
