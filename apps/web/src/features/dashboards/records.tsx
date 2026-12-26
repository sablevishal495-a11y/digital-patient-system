"use client";

import { useTranslations } from "next-intl";

import { Empty } from "@/components/ui/states";

import { DashboardQuery, Facts } from "./dashboard-query";

export function RecordsDashboard() {
  const t = useTranslations("dashboards.records_operator");
  return (
    <DashboardQuery
      name="records_operator"
      load={(api) => api.GET("/api/v1/dashboards/records-operator")}
    >
      {(data) => (
        <>
          <Facts items={[[t("departments"), data.departments.join(", ") || t("noDepartments")]]} />
          <Empty title={t("emptyTitle")}>{t("emptyText")}</Empty>
        </>
      )}
    </DashboardQuery>
  );
}
