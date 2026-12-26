import { getTranslations } from "next-intl/server";

import { RoleFolder, RolePage } from "@/components/role-page";
import { PatientDashboard } from "@/features/dashboards/patient";

export default async function Page() {
  const t = await getTranslations("dashboards.patient");
  return (
    <RolePage role="patient">
      <RoleFolder role="patient" title={t("title")}>
        <PatientDashboard />
      </RoleFolder>
    </RolePage>
  );
}
