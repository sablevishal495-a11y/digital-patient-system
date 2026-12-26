"use client";

import { useTranslations } from "next-intl";

import { Empty } from "@/components/ui/states";

import { DashboardQuery, Facts } from "./dashboard-query";

export function DoctorDashboard() {
  const t = useTranslations("dashboards.doctor");
  return (
    <DashboardQuery name="doctor" load={(api) => api.GET("/api/v1/dashboards/doctor")}>
      {(data) => (
        <>
          <Facts
            items={[[t("departments"), data.my_departments.join(", ") || t("noDepartments")]]}
          />
          <Empty title={t("emptyTitle")}>{t("emptyText")}</Empty>
        </>
      )}
    </DashboardQuery>
  );
}
