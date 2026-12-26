import { getTranslations } from "next-intl/server";

import { RoleFolder, RolePage } from "@/components/role-page";
import { WardBoyDashboard } from "@/features/dashboards/ward-boy";

export default async function Page() {
  const t = await getTranslations("dashboards.ward_boy");
  return (
    <RolePage role="ward_boy">
      <RoleFolder role="ward_boy" title={t("title")}>
        <WardBoyDashboard />
      </RoleFolder>
    </RolePage>
  );
}
