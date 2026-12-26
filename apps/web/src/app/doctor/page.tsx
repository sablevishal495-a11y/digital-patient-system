import { getTranslations } from "next-intl/server";

import { RoleFolder, RolePage } from "@/components/role-page";
import { DoctorDashboard } from "@/features/dashboards/doctor";

export default async function Page() {
  const t = await getTranslations("dashboards.doctor");
  return (
    <RolePage role="doctor">
      <RoleFolder role="doctor" title={t("title")}>
        <DoctorDashboard />
      </RoleFolder>
    </RolePage>
  );
}
