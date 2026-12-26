"use client";

import { useTranslations } from "next-intl";

import { Empty } from "@/components/ui/states";

import { DashboardQuery, Facts } from "./dashboard-query";

export function PatientDashboard() {
  const t = useTranslations("dashboards.patient");
  return (
    <DashboardQuery name="patient" load={(api) => api.GET("/api/v1/dashboards/patient")}>
      {(data) => (
        <>
          <Facts
            items={[
              [t("name"), data.full_name],
              [t("id"), data.public_id],
              [
                t("age"),
                data.age_years === null ? t("notRecorded") : t("years", { count: data.age_years }),
              ],
              [t("sex"), t(`sexes.${data.sex as "female"}`)],
            ]}
          />
          <Empty title={t("emptyTitle")}>{t("emptyText")}</Empty>
        </>
      )}
    </DashboardQuery>
  );
}
