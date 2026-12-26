"use client";

import { useTranslations } from "next-intl";

import { Empty } from "@/components/ui/states";

import { DashboardQuery, Facts } from "./dashboard-query";

export function NurseDashboard() {
  const t = useTranslations("dashboards.nurse");
  return (
    <DashboardQuery name="nurse" load={(api) => api.GET("/api/v1/dashboards/nurse")}>
      {(data) =>
        data.my_wards.length === 0 ? (
          <Empty title={t("noWardTitle")}>{t("noWardText")}</Empty>
        ) : (
          <>
            <Facts
              items={data.my_wards.map((ward) => [ward.name, t("beds", { count: ward.beds })])}
            />
            <Empty title={t("emptyTitle")}>{t("emptyText")}</Empty>
          </>
        )
      }
    </DashboardQuery>
  );
}
