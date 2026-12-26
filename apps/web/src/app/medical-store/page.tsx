import { getTranslations } from "next-intl/server";

import { RoleFolder, RolePage } from "@/components/role-page";
import { MedicalStoreDashboard } from "@/features/dashboards/medical-store";

export default async function Page() {
  const t = await getTranslations("dashboards.medical_store");
  return (
    <RolePage role="medical_store">
      <RoleFolder role="medical_store" title={t("title")}>
        <MedicalStoreDashboard />
      </RoleFolder>
    </RolePage>
  );
}
